"""Import an externally authored commit into a managed worker assignment."""
import os
import re
import subprocess

from thread_sdlc.workers.adapter import BaseWorkerAdapter, WorkerExecutionError


class HostCommitAdapter(BaseWorkerAdapter):
    def __init__(self, policy, commit, paths, base):
        super().__init__(policy)
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
            raise ValueError("Supply a full lowercase Git commit ID")
        self.commit = commit
        self.paths = set(paths)
        self.base = base

    async def start(self, assignment):
        self._assignment = assignment

    async def stream_events(self):
        assignment = self._assignment

        def git(*args):
            return subprocess.run(
                ["git", "--no-replace-objects", "-c", "core.hooksPath=" + os.devnull, *args],
                cwd=assignment.worktree_path, stdin=subprocess.DEVNULL,
                capture_output=True, check=True, timeout=60,
            ).stdout

        parents = git("rev-list", "--parents", "-n", "1", self.commit).decode().split()
        if parents != [self.commit, self.base] or git("rev-parse", "HEAD").decode().strip() != self.base:
            raise WorkerExecutionError("Candidate must directly extend the current ticket base " + self.base)
        if git("status", "--porcelain", "--untracked-files=all"):
            raise WorkerExecutionError("Assignment worktree must be clean")
        raw = git("diff-tree", "--no-renames", "-r", "--no-commit-id", "--raw", "-z", self.base, self.commit)
        entries = raw.split(b"\0")[:-1]
        if not entries:
            raise WorkerExecutionError("Candidate has no changed files")
        for metadata, encoded_path in zip(entries[::2], entries[1::2], strict=True):
            old, new = metadata.lstrip(b":").split()[:2]
            path = os.fsdecode(encoded_path)
            if {old, new} - {b"000000", b"100644", b"100755"} or path not in self.paths:
                raise WorkerExecutionError("Candidate exceeds approved file types or ticket paths")
            self._policy.enforce_write(path)
        tree = git("rev-parse", self.commit + "^{tree}").decode().strip()
        message = f"Accept host proposal {self.commit}\n\nThread-Assignment-Id: {assignment.assignment_id}"
        sha = git("commit-tree", tree, "-p", self.base, "-m", message).decode().strip()
        git("merge", "--ff-only", sha)
        yield self._redact_event("commit", "Imported assistant proposal", {
            "result_sha": sha, "source_sha": self.commit, "external_usage": "unreported",
        })

    async def abort(self):
        self._usage.aborted = True

    async def disconnect(self):
        pass
