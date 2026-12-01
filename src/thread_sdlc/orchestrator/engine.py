"""Repository-local workflow shared by human review, CLI and Copilot tools."""
from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from thread_sdlc.config.loader import load_all, load_policy_from_git_ref, load_rules_map_from_git_ref
from thread_sdlc.governance.redactor import redact_text
from thread_sdlc.state.db import StateDatabase
from thread_sdlc.state.events import EventLogger
from thread_sdlc.state.models import AnnotationRecord, CheckpointRecord, ThreadRecord, TicketRecord, VerificationRunRecord
from thread_sdlc.state.repositories import StateRepository
from thread_sdlc.workers import goldfish
from thread_sdlc.workers.adapter import MockWorkerAdapter, PausedQuota, WorkerAssignment
from thread_sdlc.workers.copilot_cli import CopilotCliSubprocessAdapter
from thread_sdlc.workers.copilot_sdk import CopilotSdkAdapter, probe_sdk
from thread_sdlc.workers.manager import WorkerManager
from thread_sdlc.workers.permissions import RolePolicy
from thread_sdlc.workers.worktree import WorktreeError, WorktreeManager

from .integration import combine
from .router import classify, protected


class InvalidTransitionError(ValueError):
    """The requested operation does not apply to the current revision or stage."""


class PlannedTicket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    title: str = Field(min_length=1)
    role: str
    depends_on: list[str] = Field(default_factory=list)
    paths: list[str] = Field(default_factory=list)
    verifies_rules: list[str] = Field(default_factory=list)


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if result.returncode:
        raise InvalidTransitionError(redact_text(result.stderr.strip()) or "Git operation failed")
    return result.stdout.rstrip("\n")


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise InvalidTransitionError(message)


class Workflow:
    def __init__(self, repo_root: Path):
        self.root = Path(repo_root).resolve()
        self.bundle = load_all(self.root)
        self.db = StateDatabase(repo_root=self.root)
        self.repo = StateRepository(self.db)
        self.events = EventLogger(self.db)
        self.worktrees = WorktreeManager(self.root)

    def _target(self) -> str:
        return _git(self.root, "rev-parse", "--verify", f"refs/heads/{self.bundle.policy.base_branch}^{{commit}}")

    def _thread(self, thread_id: str) -> ThreadRecord:
        t = self.repo.get_thread(thread_id)
        if t is None:
            raise KeyError(thread_id)
        return t

    def _ticket(self, ticket_id: str) -> TicketRecord:
        t = self.repo.get_ticket(ticket_id)
        if t is None:
            raise KeyError(ticket_id)
        return t

    def _checkpoint(self, checkpoint_id: str) -> CheckpointRecord:
        cp = self.repo.get_checkpoint(checkpoint_id)
        if cp is None:
            raise KeyError(checkpoint_id)
        return cp

    def _gates(self, track: int) -> list[str]:
        gates = self.bundle.policy.tracks.for_track(track).required_gates
        return list(dict.fromkeys((["spec", "plan"] if track == 3 else []) + gates))

    def _draft(self, track: int) -> str:
        gates = self._gates(track)
        return "SpecDraft" if "spec" in gates else "PlanDraft" if "plan" in gates else "Executing"

    def _stale(self, thread_id: str, stages: tuple[str, ...]) -> None:
        for stage in stages:
            with self.db.transaction() as conn:
                conn.execute("UPDATE checkpoints SET status='stale', waits_for_person=0 WHERE thread_id=? AND stage=? AND status IN ('pending','approved')", (thread_id, stage))

    def _refresh(self, thread_id: str) -> ThreadRecord:
        with self.db.transaction():
            self.bundle = load_all(self.root)
            t = self._thread(thread_id)
            if t.status in ("Completed", "Merging"):
                return t
            current = self._target()
            if t.base_sha != current:
                self._stale(t.id, ("spec", "plan", "diff"))
                self.repo.update_thread(t.id, base_sha=current, status=self._draft(t.track))
                self.events.emit(t.id, "base_changed", {"previous": t.base_sha, "current": current})
            return self._thread(t.id)

    def start_or_resume(self, request: str = "", artifacts: list[str] | None = None, thread_id: str | None = None) -> dict:
        if thread_id or not request.strip():
            return self.status(thread_id)
        track, reasons = classify(request, artifacts or [], self.bundle.policy)
        with self.db.transaction():
            t = ThreadRecord(id=f"t-{uuid4().hex}", title=redact_text(request.strip())[:120], goal=redact_text(request), base_sha=self._target(), track=track, risk_reasons=reasons)
            self.repo.create_thread(t)
            self.events.emit(t.id, "Classified", {"track": track, "artifacts": artifacts or []})
            self.repo.update_thread(t.id, status=self._draft(track))
        return self.status(t.id)

    def status(self, thread_id: str | None = None) -> dict:
        if thread_id is None:
            latest = self.repo.get_latest_thread()
            if latest is None:
                raise KeyError("No active thread")
            thread_id = latest.id
        t = self._refresh(thread_id)
        cps = self.repo.list_checkpoints(t.id)
        snapshot = {"thread": t.model_dump(), "tickets": [v.model_dump() for v in self.repo.list_tickets(t.id)],
                "checkpoints": [v.model_dump() for v in cps],
                "annotations": [v.model_dump() for cp in cps for v in self.repo.list_annotations(cp.id)],
                "events": [v.model_dump() for v in self.events.list_events(t.id)],
                "verification_runs": [v.model_dump() for v in self.repo.list_verification_runs(t.id)]}
        if self.bundle.config.features.m3a:
            snapshot["integration"] = self.integration_status(t.id)
        return snapshot

    def _escalate(self, t: ThreadRecord, paths: list[str]) -> bool:
        cap = self.bundle.policy.tracks.for_track(t.track).max_files
        reasons = protected(paths, self.bundle.policy)
        if cap and len(set(paths)) > cap:
            reasons.append("File count exceeds track limit")
        if t.track == 3 or not reasons:
            return False
        self._stale(t.id, ("spec", "plan", "diff"))
        self.repo.update_thread(t.id, track=3, status="SpecDraft", risk_reasons=reasons)
        self.events.emit(t.id, "Escalated", {"track": 3, "reasons": reasons})
        return True

    def plan_tickets(self, thread_id: str, tickets: list[dict]) -> dict:
        proposed = [PlannedTicket.model_validate(x) for x in tickets]
        ids = {x.id for x in proposed}
        _require(bool(ids) and len(ids) == len(proposed), "Provide uniquely named tickets")
        with self.db.transaction():
            t = self._refresh(thread_id)
            existing = self.repo.list_tickets(t.id)
            _require(t.status == "PlanDraft" or (t.status == "Executing" and t.track == 1 and not existing), "A new ticket plan requires a draft stage")
            known = {x.id: x for x in existing}
            graph = {x.id: x.depends_on for x in existing}
            graph.update({x.id: x.depends_on for x in proposed})
            for item in proposed:
                _require(not self.bundle.config.features.m3a or item.id != "integration", "Reserved integration branch name")
                old = self.repo.get_ticket(item.id)
                _require(old is None or old.thread_id == t.id, "Ticket ID already in use")
                _require(item.role in self.bundle.scope.roles and set(item.depends_on) <= graph.keys(), "Unknown role or dependency")
                if item.id in known:
                    _require(known[item.id].status == "pending", "Started ticket cannot be rewritten")
            try:
                list(TopologicalSorter(graph).static_order())
            except CycleError as exc:
                raise InvalidTransitionError("Ticket dependencies contain a cycle") from exc
            self.repo.upsert_tickets(t.id, [TicketRecord(thread_id=t.id, **x.model_dump()) for x in proposed])
            self._escalate(t, [p for x in self.repo.list_tickets(t.id) for p in x.paths])
        return self.status(t.id)

    def save_checkpoint(self, thread_id: str, stage: str, content_md: str, artifact_path: str | None = None) -> dict:
        stage = stage.lower()
        _require(stage in ("spec", "plan", "summary") and bool(content_md.strip()), "Supply a spec, plan or summary with content")
        with self.db.transaction():
            t = self._refresh(thread_id)
            content_md = redact_text(content_md)
            digest = _digest(content_md)
            cp = self.repo.get_latest_checkpoint(t.id, stage)
            if cp and cp.content_sha256 == digest and cp.git_head_sha == t.base_sha and cp.status in ("pending", "approved", "saved"):
                return cp.model_dump()
            if stage == "summary":
                _require(t.status in ("Executing", "WaitingDiffApproval", "Verifying"), "Summary requires execution")
                status, successor = "saved", t.status
            else:
                _require(t.status in (f"{stage.title()}Draft", f"Waiting{stage.title()}Approval") or
                         (cp is not None and cp.status == "approved" and t.status in ("PlanDraft", "Executing", "WaitingDiffApproval") and not self.repo.list_running_assignments(t.id)),
                         "Checkpoint not allowed in this stage")
                self._stale(t.id, ("spec", "plan", "diff") if stage == "spec" else ("plan", "diff"))
                if stage == "plan":
                    _require(bool(self.repo.list_tickets(t.id)), "Register tickets before reviewing the plan")
                status = "pending"
                successor = "PlanDraft" if stage == "spec" else "Executing"
                self.repo.update_thread(t.id, status=f"Waiting{stage.title()}Approval")
            cp = CheckpointRecord(id=f"cp-{uuid4().hex}", thread_id=t.id, stage=stage, content_md=content_md, content_sha256=digest, git_head_sha=t.base_sha, gate_type=stage, permitted_next_stage=successor, status=status, waits_for_person=status=="pending")
            self.repo.create_checkpoint(cp)
            self.events.emit(t.id, "checkpoint_saved", {"checkpoint": cp.id, "stage": stage, "artifact": artifact_path})
            return cp.model_dump()

    def check_review(self, thread_id: str, checkpoint_id: str | None = None) -> dict:
        self._refresh(thread_id)
        cp = self._checkpoint(checkpoint_id) if checkpoint_id else self.repo.get_latest_checkpoint(thread_id)
        _require(cp is not None and cp.thread_id == thread_id, "Review not found for thread")
        return {"checkpoint": cp.model_dump(), "annotations": [a.model_dump() for a in self.repo.list_annotations(cp.id)]}

    def annotate(self, checkpoint_id: str, comment: str, target_type: str = "section", file_path: str | None = None, line_or_section: str | None = None) -> dict:
        with self.db.transaction():
            cp = self._checkpoint(checkpoint_id)
            self._refresh(cp.thread_id)
            _require(self._checkpoint(cp.id).status == "pending" and bool(comment.strip()), "Comment requires a current open review")
            return self.repo.create_annotation(AnnotationRecord(id=f"note-{uuid4().hex}", checkpoint_id=cp.id, comment=redact_text(comment.strip()), target_type=target_type, file_path=file_path, line_or_section=line_or_section)).model_dump()

    def decide(self, checkpoint_id: str, decision: str, content_sha256: str, git_head_sha: str, reason: str = "") -> dict:
        cp = self._checkpoint(checkpoint_id)
        self._refresh(cp.thread_id)
        with self.db.transaction():
            cp = self._checkpoint(checkpoint_id)
            t = self._thread(cp.thread_id)
            _require(decision in ("approved", "changes_requested"), "Unknown decision")
            _require(cp.content_sha256 == content_sha256 == _digest(cp.content_md) and cp.git_head_sha == git_head_sha, "Reviewed revision differs")
            _require(t.base_sha == self._target(), "Target branch moved")
            if cp.status == decision:
                return cp.model_dump()
            _require(cp.status == "pending" and t.status == f"Waiting{cp.stage.title()}Approval", "Review is closed or superseded")
            if decision == "changes_requested":
                _require(bool(reason.strip()), "Supply a blocking reason")
                self.annotate(cp.id, reason, target_type="changes_requested")
                next_stage = "Executing" if cp.stage == "diff" else f"{cp.stage.title()}Draft"
            else:
                _require(cp.stage in ("spec","plan"), "Use the guarded merge operation to approve a diff")
                next_stage = cp.permitted_next_stage
            self.repo.update_thread(t.id, status=next_stage)
            self.repo.update_checkpoint_decision(cp.id,status=decision,decision=decision)
            self.events.emit(t.id, "review_decided", {"checkpoint":cp.id, "decision":decision})
            return self._checkpoint(cp.id).model_dump()

    def _check_documents(self, t: ThreadRecord) -> None:
        for stage in self._gates(t.track):
            if stage == "diff":
                continue
            cp = self.repo.get_latest_checkpoint(t.id, stage)
            _require(cp is not None and cp.status == "approved" and cp.git_head_sha == t.base_sha and cp.content_sha256 == _digest(cp.content_md), f"Current {stage} approval required")

    def _adapter(self, policy):
        kind = self.bundle.config.adapter
        if kind == "host":
            raise ValueError("The host adapter requires thread flow submit with a candidate commit")
        if kind == "mock":
            return MockWorkerAdapter(policy)
        if kind == "sdk" or (kind == "auto" and probe_sdk().available):
            return CopilotSdkAdapter(policy)
        return CopilotCliSubprocessAdapter(policy)

    def _review_adapter(self, policy: RolePolicy):
        if self.bundle.config.adapter == "mock":
            return MockWorkerAdapter(policy, scenario="readonly_review")
        return self._adapter(policy)

    def _goldfish_checkpoint(self, thread_id: str, checkpoint_id: str) -> tuple[ThreadRecord, CheckpointRecord]:
        t = self._refresh(thread_id)
        _require(self.bundle.config.features.m3b, "Goldfish reviews are disabled")
        cp = self._checkpoint(checkpoint_id)
        _require(cp.thread_id == t.id and cp.stage in ("spec", "diff") and cp.status in ("pending", "approved")
                 and cp.content_sha256 == _digest(cp.content_md) and t.status not in ("Completed", "Merging"),
                 "Review requires a current spec or diff checkpoint")
        if cp.stage == "spec":
            _require(cp.git_head_sha == t.base_sha, "Review checkpoint base moved")
        else:
            proposal = (self.integration_diff(t.id) if self.bundle.config.features.m3a
                        else self.diff(self._latest_proposal(t.id).id))
            _require(cp.git_head_sha == proposal["head_sha"] and cp.content_md == proposal["diff"],
                     "Review checkpoint proposal changed")
        return t, cp

    async def goldfish_review(
        self, thread_id: str, checkpoint_id: str, profiles: list[str] | None = None,
    ) -> dict:
        """Review a spec or diff in separately isolated, fresh read-only sessions."""
        with self.db.transaction() as conn:
            t, cp = self._goldfish_checkpoint(thread_id, checkpoint_id)
            bundle = self.bundle
            used = conn.execute(
                "SELECT count(*) FROM events WHERE thread_id = ? AND type = 'goldfish_started'", (t.id,),
            ).fetchone()[0]
            available = bundle.policy.caps.max_goldfish_reviews - used
            _require(available > 0, "Goldfish review cap reached")
            selected = list(goldfish.PROFILES)[:available] if profiles is None else profiles
            _require(bool(selected) and len(set(selected)) == len(selected)
                     and set(selected) <= goldfish.PROFILES.keys(), "Supply distinct supported review profiles")
            _require(len(selected) <= available, "Goldfish review cap reached")
            constitution = redact_text(_git(self.root, "show", f"{t.base_sha}:.thread/constitution.md"))
            attempts = []
            for profile in selected:
                attempt = {"review_id": f"review-{uuid4().hex}", "checkpoint_id": cp.id,
                           "profile": profile, "commit_sha": cp.git_head_sha}
                self.events.emit(t.id, "goldfish_started", attempt)
                attempts.append(attempt)

        reviews = []
        for attempt in attempts:
            details = dict(attempt)
            try:
                worktree = self.worktrees.detached_checkout(cp.git_head_sha)
                with worktree as path:
                    policy = RolePolicy(role="reviewer_readonly", worktree_root=path, readonly=True)
                    adapter = self._review_adapter(policy)
                    remaining = bundle.policy.caps.max_credits_per_thread - self._thread(t.id).credits_used
                    _require(remaining > 0, "Thread credit budget exhausted")
                    assignment = WorkerAssignment(
                        assignment_id=attempt["review_id"], thread_id=t.id, ticket_id=cp.id,
                        role=policy.role, instructions=goldfish.instructions(
                            attempt["profile"], constitution, cp.stage, cp.content_md,
                        ),
                        worktree_path=path, base_sha=cp.git_head_sha,
                        max_turns=bundle.policy.caps.max_turns_per_assignment, max_credits=remaining,
                        metadata={"purpose": "goldfish"},
                    )
                    try:
                        findings = await goldfish.collect_review(adapter, assignment, policy)
                    finally:
                        try:
                            await adapter.disconnect()
                        finally:
                            usage = adapter.usage_metrics()
                            self.repo.increment_thread_usage(
                                t.id, credits_delta=usage.credits_used, turns_delta=usage.turns_used,
                            )
                    _require(_git(path, "rev-parse", "HEAD") == cp.git_head_sha and
                             not _git(path, "status", "--porcelain"), "Reviewer changed its checkout")
                with self.db.transaction():
                    _, current = self._goldfish_checkpoint(t.id, cp.id)
                    _require(self.bundle == bundle and current.content_sha256 == cp.content_sha256
                             and current.git_head_sha == cp.git_head_sha, "Checkpoint changed during review")
                    for finding in findings:
                        self.repo.create_annotation(AnnotationRecord(
                            id=f"note-{uuid4().hex}", checkpoint_id=cp.id, target_type="goldfish",
                            file_path=finding["path"], line_or_section=str(finding["line"]) if finding["line"] else None,
                            comment=f'{attempt["profile"]} ({finding["severity"]}): {finding["summary"]}',
                        ))
                    details.update(status="completed", findings=findings)
                    self.events.emit(t.id, "goldfish_completed", details)
            except asyncio.CancelledError:
                self.events.emit(t.id, "goldfish_failed", {**details, "error": "Review cancelled"})
                raise
            except Exception as exc:
                details.update(status="failed", error=redact_text(str(exc)))
                self.events.emit(t.id, "goldfish_failed", details)
            reviews.append(details)
        return {"thread_id": t.id, "checkpoint_id": cp.id, "reviews": reviews}

    def _latest_proposal(self, thread_id: str) -> TicketRecord:
        completed = [x for x in self.repo.list_tickets(thread_id) if x.status == "done" and x.result_sha]
        for ticket in reversed(completed):
            if all(self._ancestor(x.result_sha, ticket.result_sha) for x in completed):
                return ticket
        raise InvalidTransitionError("A single proposal containing the completed tickets is required")

    def _ancestor(self, ancestor: str, head: str) -> bool:
        return subprocess.run(["git","merge-base","--is-ancestor",ancestor,head], cwd=self.root, capture_output=True).returncode == 0

    def _parallel_heads(self, thread_id: str, dependencies: list[str] | None = None) -> list[tuple[str, str]]:
        tickets = {ticket.id: ticket for ticket in self.repo.list_tickets(thread_id)}
        selected = set(tickets) if dependencies is None else set(dependencies)
        stack = list(selected)
        while stack:
            ticket = tickets[stack.pop()]
            for dependency in ticket.depends_on:
                if dependency not in selected:
                    selected.add(dependency)
                    stack.append(dependency)
        graph = {key: sorted(tickets[key].depends_on) for key in sorted(selected)}
        heads = []
        for key in TopologicalSorter(graph).static_order():
            ticket = tickets[key]
            _require(ticket.status == "done" and bool(ticket.result_sha), "All integration tickets must be complete")
            heads.append((key, self.diff(key)["head_sha"]))
        return heads

    def _integration_ref(self, thread_id: str) -> str:
        return "refs/heads/" + self.worktrees.branch_name(thread_id, "integration")

    def _integration_head(self, thread_id: str) -> str | None:
        result = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", self._integration_ref(thread_id) + "^{commit}"],
            cwd=self.root, text=True, capture_output=True, check=False,
        )
        _require(result.returncode in (0, 1), "Could not read integration branch")
        return result.stdout.strip() or None

    def _combine_head(self, t: ThreadRecord, heads: list[tuple[str, str]], *, publish: bool = False) -> str:
        previous = self._integration_head(t.id) if publish else None
        try:
            with self.worktrees.detached_checkout(t.base_sha) as path:
                combine(path, heads)
                head = _git(path, "rev-parse", "HEAD")
        except WorktreeError as exc:
            raise InvalidTransitionError(redact_text(str(exc))) from exc
        if publish and head != previous:
            _git(self.root, "update-ref", self._integration_ref(t.id), head, previous or "0" * len(head))
        return head

    def integration_status(self, thread_id: str) -> dict:
        """Read the published integration branch without building a proposal."""
        _require(self.bundle.config.features.m3a, "Parallel integration is disabled")
        t = self._thread(thread_id)
        return {
            "branch": self.worktrees.branch_name(t.id, "integration"),
            "head_sha": self._integration_head(t.id),
            "base_sha": t.base_sha,
        }

    def integration_diff(self, thread_id: str) -> dict:
        """Return the current combined proposal for the authenticated reviewer."""
        t = self._thread(thread_id)
        head = self.integration_status(thread_id)["head_sha"]
        heads = self._parallel_heads(thread_id)
        _require(bool(head) and bool(heads) and self._ancestor(t.base_sha, head)
                 and all(self._ancestor(sha, head) for _, sha in heads), "No current combined proposal")
        return {"thread_id": t.id, "base_sha": t.base_sha, "head_sha": head,
                "target_branch": self.bundle.policy.base_branch,
                "diff": redact_text(_git(self.root, "diff", "--no-ext-diff", "--no-textconv", t.base_sha, head, "--"))}

    async def dispatch_ready(self, thread_id: str, instructions: dict[str, str] | None = None) -> dict:
        """Run one wave of dependency-ready tickets under the repository worker cap."""
        with self.db.transaction():
            t = self._refresh(thread_id)
            _require(self.bundle.config.features.m3a, "Parallel dispatch is disabled")
            _require(t.status == "Executing", "Dispatch requires an executing thread")
            self._check_documents(t)
            tickets = self.repo.list_tickets(t.id)
            done = {ticket.id for ticket in tickets if ticket.status == "done"}
            running = {row.ticket_id for row in self.repo.list_running_assignments(t.id)}
            _require(set(instructions or ()) <= {ticket.id for ticket in tickets}, "Unknown ticket instructions")
            ready = [ticket for ticket in tickets if ticket.id not in running and ticket.id not in done
                     and set(ticket.depends_on) <= done]
            available = max(0, self.bundle.policy.caps.max_workers_per_thread - len(running))
            wave = ready[:available]
        outcome = await asyncio.gather(*(
            self.dispatch_worker(t.id, ticket.id, (instructions or {}).get(ticket.id, ticket.title))
            for ticket in wave
        ), return_exceptions=True)
        results = {}
        for ticket, result in zip(wave, outcome):
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, Exception):
                status = "paused_quota" if isinstance(result, PausedQuota) else "failed"
                results[ticket.id] = {"status": status, "error": redact_text(str(result))}
            else:
                results[ticket.id] = result
        return {"results": results, "deferred": [ticket.id for ticket in ready[available:]]}

    def dependency_handoff(self, ticket: TicketRecord) -> list[dict]:
        """Transmit only declared prerequisite identities and immutable results."""
        records = []
        events = self.events.list_events(ticket.thread_id) if ticket.depends_on else []
        for key in ticket.depends_on:
            parent = self._ticket(key)
            _require(parent.thread_id == ticket.thread_id and parent.status == "done"
                     and bool(parent.result_sha), "Dependency has no completed result")
            record = {"producer_ticket": parent.id, "result_sha": parent.result_sha}
            receipts = {}
            for event in events:
                if event.type == "tool_finished":
                    receipt = json.loads(event.payload_json)
                    if receipt.get("ticket_id") == key and receipt.get("head_sha") == parent.result_sha:
                        receipts[receipt["tool"]] = {"call_id": receipt["call_id"], "outcome": receipt["outcome"]}
            if receipts:
                record["tool_receipts"] = receipts
            records.append(record)
        return records

    def sandbox_tool(self, thread_id: str, ticket_id: str, name: str) -> dict:
        from thread_sdlc.workers.sandbox import run_tool

        with self.db.transaction():
            thread = self._refresh(thread_id)
            ticket = self._ticket(ticket_id)
            _require(ticket.thread_id == thread.id and ticket.status == "done"
                     and bool(ticket.result_sha), "Tool requires a completed ticket from this thread")
            _require(thread.status in {"Executing", "Verifying", "WaitingDiffApproval"},
                     "Tool requires an approved execution stage")
            self._check_documents(thread)
            tool = load_policy_from_git_ref(self.root, thread.base_sha).sandbox_tools.get(name)
            _require(tool is not None and ticket.role in tool.roles, "Tool unavailable for this role")
            call = {"call_id": uuid4().hex, "ticket_id": ticket.id, "tool": name,
                    "role": ticket.role, "base_sha": thread.base_sha, "head_sha": ticket.result_sha}
            assignment = None
            if tool.kind == "review_agent":
                assignment = {**call, "task": ticket.title, "rules": ticket.verifies_rules,
                              "dependencies": self.dependency_handoff(ticket)}
            self.events.emit(thread.id, "tool_started", call)
        try:
            outcome = run_tool(self.root, ticket.result_sha, tool, assignment)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            self.events.emit(thread.id, "tool_error", {**call, "error": type(error).__name__})
            raise
        receipt = {**call, "outcome": outcome}
        self.events.emit(thread.id, "tool_finished", receipt)
        return receipt

    def _worker_base(self, t, ticket, parallel):
        if parallel:
            _require(ticket.id != "integration", "Reserved integration branch name")
            return self._combine_head(t, self._parallel_heads(t.id, ticket.depends_on)) if ticket.depends_on else t.base_sha
        else:
            completed = [x for x in self.repo.list_tickets(t.id) if x.status == "done"]
            return self._latest_proposal(t.id).result_sha if completed else t.base_sha

    def host_assignment(self, thread_id: str, ticket_id: str) -> dict:
        with self.db.transaction():
            t = self._refresh(thread_id)
            ticket = self._ticket(ticket_id)
            _require(self.bundle.config.adapter == "host", "Configure the host adapter first")
            _require(t.status == "Executing" and ticket.thread_id == t.id, "Execution approval required")
            self._check_documents(t)
            _require(all(self._ticket(dep).status == "done" for dep in ticket.depends_on), "Dependencies incomplete")
            return {"ticket": ticket.model_dump(mode="json"),
                    "base_sha": self._worker_base(t, ticket, self.bundle.config.features.m3a),
                    "handoff": self.dependency_handoff(ticket)}

    async def dispatch_worker(self, thread_id: str, ticket_id: str, instructions: str, *, host_commit: str | None = None) -> dict:
        with self.db.transaction():
            t = self._refresh(thread_id)
            ticket = self._ticket(ticket_id)
            _require(ticket.thread_id == t.id and t.status == "Executing", "Dispatch requires an executing thread and its ticket")
            self._check_documents(t)
            _require(all(self._ticket(dep).status == "done" for dep in ticket.depends_on), "Ticket dependencies are incomplete")
            if ticket.status == "done":
                return {"status":"completed", "result_sha":ticket.result_sha,"worker_invoked":False}
            model = load_policy_from_git_ref(self.root, t.base_sha).models_by_role.get(ticket.role)
            if ticket.verifies_rules:
                rules = load_rules_map_from_git_ref(self.root, t.base_sha).rules
                references = [{"rule": key, "tests": rules[key].test_nodeids[:8]}
                              for key in ticket.verifies_rules[:16] if key in rules]
                if references:
                    instructions += "\nMapped acceptance tests:\n" + json.dumps(references)[:4000]
            handoff = self.dependency_handoff(ticket)
            if handoff:
                instructions += "\nCompleted prerequisites (repository references):\n" + json.dumps(handoff)
            bundle = self.bundle
            parallel = bundle.config.features.m3a
            base = self._worker_base(t, ticket, parallel)

        def confirm_assignment() -> None:
            current = self._refresh(thread_id)
            _require(self.bundle == bundle and current.base_sha == t.base_sha and current.status == "Executing",
                     "Policy or execution stage changed before dispatch")
            self._check_documents(current)
            _require(self._ticket(ticket.id) == ticket, "Ticket changed before dispatch")

        policy = bundle.policy
        if not parallel and policy.caps.max_workers_per_thread != 1:
            policy = policy.model_copy(update={"caps": policy.caps.model_copy(update={"max_workers_per_thread": 1})})
        factory = self._adapter
        if host_commit is not None:
            from thread_sdlc.workers.host import HostCommitAdapter
            _require(bundle.config.adapter == "host", "Host submission requires the host adapter")
            def factory(role_policy):
                return HostCommitAdapter(role_policy, host_commit, ticket.paths, base)
        manager = WorkerManager(repo_root=self.root, db=self.db, policy=policy, scope=bundle.scope, adapter_factory=factory)
        result = await manager.dispatch_ticket(thread_id, ticket_id, instructions, base_ref=base, model=model,
                                               before_reservation=confirm_assignment, parallel=parallel)
        return result.model_dump(mode="json")

    def diff(self, ticket_id: str) -> dict:
        ticket = self._ticket(ticket_id)
        t = self._thread(ticket.thread_id)
        _require(bool(ticket.result_sha and ticket.worktree_branch), "Ticket has no proposal")
        head = _git(self.root, "rev-parse", "--verify", f"refs/heads/{ticket.worktree_branch}^{{commit}}")
        _require(ticket.result_sha == head, "Proposal changed after assignment")
        return {"ticket_id":ticket.id, "thread_id":t.id, "base_sha":t.base_sha,"head_sha":head,"target_branch":self.bundle.policy.base_branch,
                "diff":redact_text(_git(self.root,"diff","--no-ext-diff","--no-textconv",t.base_sha,head,"--"))}

    def verify(self, thread_id: str, ticket_id: str | None = None) -> dict:
        from thread_sdlc.governance.engine import verify_repository
        with self.db.transaction():
            t = self._refresh(thread_id)
            bundle = self.bundle
            parallel = bundle.config.features.m3a
            _require(t.status in ("Executing", "Verifying", "WaitingDiffApproval"), "Execution approval required before verifying")
            self._check_documents(t)
            ticket = self._ticket(ticket_id) if ticket_id else None
            _require(ticket is None or ticket.thread_id == t.id, "Ticket belongs to another thread")
            if parallel:
                _require(not self.repo.list_running_assignments(t.id), "Wait for all running tickets before integration")
                heads = self._parallel_heads(t.id)
                _require(bool(heads), "No integration tickets to verify")
                self._combine_head(t, heads, publish=True)
                proposal = self.integration_diff(t.id)
            else:
                ticket = ticket or self._latest_proposal(t.id)
                proposal = self.diff(ticket.id)
                wt = self.worktrees.worktree_path_for(ticket.id)
                _require(_git(wt, "rev-parse", "HEAD") == proposal["head_sha"] and
                         not _git(wt, "status", "--porcelain"), "Verification requires a clean proposal")
            head = proposal["head_sha"]
            paths = _git(self.root, "diff", "--name-only", "--no-renames", "-z", t.base_sha, head, "--").split("\x00")
            if self._escalate(t,[p for p in paths if p]):
                return {"passed": False,"status":"Escalated","thread":self._thread(t.id).model_dump()}
            self._stale(t.id, ("diff",))
            self.repo.update_thread(t.id,status="Verifying")

        if parallel:
            with self.worktrees.detached_checkout(head) as wt:
                report = verify_repository(wt, base_sha=t.base_sha)
        else:
            report = verify_repository(wt, base_sha=t.base_sha)
        with self.db.transaction():
            current = self._refresh(t.id)
            current_proposal = self.integration_diff(t.id) if parallel else self.diff(ticket.id)
            _require(self.bundle == bundle and current.status == "Verifying" and current.base_sha == t.base_sha
                     and report.commit_sha == head == current_proposal["head_sha"],
                     "Proposal or review stage changed during verification")
            run = VerificationRunRecord(id=f"run-{uuid4().hex}",thread_id=t.id,commit_sha=head,mode="local",passed=report.passed,scorecard=report.scorecard,rule_evidence=report.rule_evidence)
            self.repo.create_verification_run(run)
            next_stage = "Executing"
            tickets = self.repo.list_tickets(t.id)
            if report.passed and all(x.status == "done" for x in tickets) and (parallel or self._latest_proposal(t.id).result_sha == head):
                content = proposal["diff"]
                cp = CheckpointRecord(id=f"cp-{uuid4().hex}",thread_id=t.id,stage="diff",content_md=content,content_sha256=_digest(content),git_head_sha=head,gate_type="diff",permitted_next_stage="Completed",waits_for_person=True)
                self.repo.create_checkpoint(cp)
                next_stage = "WaitingDiffApproval"
            self.repo.update_thread(t.id,status=next_stage)
            self.events.emit(t.id, "verification_finished", {"run":run.id,"passed":run.passed,"head":head})
            return run.model_dump()

    def _merge_intent(self, thread_id: str) -> dict | None:
        with self.db.read_connection() as conn:
            row = conn.execute("SELECT payload_json FROM events WHERE thread_id=? AND type='merge_intent' ORDER BY id DESC LIMIT 1",(thread_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def merge(self, ticket_id: str, expected_head: str, expected_base: str) -> dict:
        ticket = self._ticket(ticket_id)
        return self._merge(ticket.thread_id, ticket_id, expected_head, expected_base)

    def merge_integration(self, thread_id: str, expected_head: str, expected_base: str) -> dict:
        """Apply human approval only to the exact verified combined proposal."""
        return self._merge(thread_id, None, expected_head, expected_base)

    def _merge(self, thread_id: str, ticket_id: str | None, expected_head: str, expected_base: str) -> dict:
        with self.db.transaction():
            t = self._refresh(thread_id)
            _require((ticket_id is None) == self.bundle.config.features.m3a,
                     "Use the merge operation matching the active integration mode")
            intent = self._merge_intent(t.id)
            if t.status in ("Completed","Merging"):
                _require(intent is not None and (ticket_id,expected_head,expected_base)==(intent["ticket_id"],intent["head"],intent["base"]), "Different merge already recorded")
                if t.status == "Completed":
                    return {"status":"Completed","result_sha":expected_head}
            else:
                _require(t.status=="WaitingDiffApproval", "Final review required")
                self._check_documents(t)
                cp = self.repo.get_latest_checkpoint(t.id,"diff")
                run = self.repo.get_latest_verification_run(t.id,expected_head)
                _require(cp is not None and cp.status=="pending" and cp.git_head_sha == expected_head and run is not None and run.passed, "Current verification and diff review required")
                proposal = self.integration_diff(t.id) if ticket_id is None else self.diff(ticket_id)
                _require(proposal["head_sha"] == expected_head and self._target() == t.base_sha == expected_base,
                         "Review revision or target moved")
                _require(ticket_id is None or self._latest_proposal(t.id).result_sha == expected_head,
                         "Review the final ticket proposal")
                _require(
                    cp.content_sha256 == _digest(cp.content_md) and cp.content_md == proposal["diff"],
                    "Reviewed diff content differs from the proposal",
                )
                _require(all(x.status=="done" for x in self.repo.list_tickets(t.id)) and self._ancestor(expected_base,expected_head),"All tickets must be ready on a fast-forward proposal")
                intent = {"ticket_id":ticket_id,"head":expected_head,"base":expected_base,"checkpoint":cp.id,"target":self.bundle.policy.base_branch}
                self.events.emit(t.id,"merge_intent",intent)
                self.repo.update_thread(t.id,status="Merging")

        # Git checks the lease while holding its ref lock. updateInstead also
        # protects dirty checked-out target files and synchronizes a clean tree.
        with self.db.transaction():
            target_ref = f"refs/heads/{intent['target']}"
            current = _git(self.root,"rev-parse","--verify",target_ref)
            if current == expected_base:
                try:
                    # A local push launches a separate receiver. Set its
                    # checked-out branch and hook behavior on that process.
                    _git(
                        self.root, "push", "--no-verify",
                        "--receive-pack=git -c receive.denyCurrentBranch=updateInstead -c core.hooksPath=/dev/null receive-pack",
                        f"--force-with-lease={target_ref}:{expected_base}",
                        str(self.root), f"{expected_head}:{target_ref}",
                    )
                except InvalidTransitionError:
                    if _git(self.root,"rev-parse","--verify",target_ref) != expected_head:
                        # Preserve intent to reconcile an interrupted submission.
                        raise
            _require(_git(self.root,"rev-parse","--verify",target_ref) == expected_head, "Merge target moved; refresh the review")
            cp = self._checkpoint(intent["checkpoint"])
            if cp.status != "approved":
                self.repo.update_checkpoint_decision(cp.id,status="approved",decision="approved")
                self.events.emit(t.id,"merged",intent)
            self.repo.update_thread(t.id,status="Completed")
            return {"status":"Completed","result_sha":expected_head,"target":intent["target"]}

    def complete(self, thread_id: str) -> dict:
        t = self._refresh(thread_id)
        _require(t.status == "Completed" and self._merge_intent(t.id) is not None, "Complete requires the human merge receipt")
        return self.status(t.id)
