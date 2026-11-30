"""Typer CLI entrypoint for `thread` (`thread-sdlc`)."""

from __future__ import annotations

from pathlib import Path

import typer

from thread_sdlc.cli.flow import flow
from thread_sdlc.cli.doctor import run_doctor_command

app = typer.Typer(
    name="thread",
    help="Thread (thread-sdlc) — Repository-native Agentic SDLC orchestrator.",
    no_args_is_help=True,
)


app.add_typer(flow, name="flow")


@app.callback()
def main_callback() -> None:
    """Thread (thread-sdlc) CLI."""


@app.command("evaluate-plan")
def evaluate_plan_command(question: str, plan: Path, repo: Path = typer.Option(Path(".")),
                          revision: str = typer.Option("HEAD", "--revision")):
    """Evaluate proposed rule-to-test links against the selected revision."""
    import json
    from thread_sdlc.config.loader import load_rules_map_from_git_ref, resolve_base_commit
    from thread_sdlc.context.impact import evaluate_plan

    sha = resolve_base_commit(repo, explicit_base_ref=revision)
    try:
        proposal = json.loads(plan.read_text(encoding="utf-8"))
        result = evaluate_plan(question, load_rules_map_from_git_ref(repo, sha), proposal)
    except (OSError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(json.dumps({"revision": sha, **result}, indent=2))
    if not result["passed"]:
        raise typer.Exit(1)


@app.command("impact")
def impact_command(question: str, repo: Path = typer.Option(Path(".")),
                   revision: str = typer.Option("HEAD", "--revision")):
    """Show concepts, requirements and expected tests for a natural-language request."""
    import json
    from thread_sdlc.config.loader import load_rules_map_from_git_ref, resolve_base_commit
    from thread_sdlc.context.impact import impact

    sha = resolve_base_commit(repo, explicit_base_ref=revision)
    result = impact(question, load_rules_map_from_git_ref(repo, sha))
    typer.echo(json.dumps({"revision": sha, **result}, indent=2))


@app.command("doctor")
def doctor_command(
    spike: bool = typer.Option(
        False,
        "--spike",
        help="Run the M0/M1 Org Copilot Spike diagnostic harness (SDK vs CLI, scope, <2s abort, PausedQuota).",
    ),
    repo: Path = typer.Option(
        Path("."),
        "--repo",
        help="Target repository path.",
    ),
    output: Path | None = typer.Option(
        None,
        "--output",
        help="Optional path to write the Markdown diagnostic report.",
    ),
    require_live: bool = typer.Option(
        False,
        "--require-live",
        help="Exit non-zero when live Copilot Business CLI/SDK auth is unavailable.",
    ),
) -> None:
    """Diagnose local environment, Copilot SDK/CLI adapters, permissions, and quota handling."""
    exit_code = run_doctor_command(
        spike=spike,
        repo=repo,
        output=output,
        require_live=require_live,
    )
    if exit_code != 0:
        raise typer.Exit(code=exit_code)


@app.command("init")
def init_command(repo: Path = typer.Option(Path(".")), dry_run: bool = False):
    """Adopt Thread in a repository. Preview the patch with --dry-run."""
    from thread_sdlc.compiler.engine import apply
    typer.echo(apply(repo, initialize=True, preview=dry_run))


@app.command("export")
def export_command(
    repo: Path = typer.Option(..., "--repo", help="Destination checkout or staging directory."),
    dry_run: bool = typer.Option(False, help="Preview the portable file changes."),
    check: bool = typer.Option(False, help="Exit 1 if the portable files need an update."),
):
    """Export the install-free repository profile from a maintainer machine."""
    from thread_sdlc.compiler.engine import apply

    try:
        patch = apply(repo, portable=True, preview=dry_run or check)
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error), param_hint="--repo") from error
    typer.echo(patch)
    if check and patch:
        raise typer.Exit(1)


@app.command("compile")
def compile_command(repo: Path = typer.Option(Path(".")), check: bool = False):
    """Refresh the generated agent and repository integrations."""
    from thread_sdlc.compiler.engine import apply
    patch = apply(repo, preview=check)
    typer.echo(patch)
    if check and patch:
        raise typer.Exit(1)


@app.command("verify")
def verify_command(
    repo: Path = typer.Option(Path(".")),
    ci: bool = False,
    base_ref: str | None = typer.Option(None, help="Base Git ref or commit for verification."),
):
    """Verify the current checkout and emit the rule evidence."""
    from thread_sdlc.governance.engine import verify_repository
    report = verify_repository(repo.resolve(), ci=ci, base_sha=base_ref)
    typer.echo(report.model_dump_json(indent=2))
    if not report.passed:
        raise typer.Exit(1)


@app.command("mcp")
def mcp_command(repo: Path = typer.Option(Path("."))):
    """Serve the repository tools to VS Code over standard I/O."""
    from thread_sdlc.mcp_server.server import run
    run(repo.resolve())


@app.command("tool")
def tool_command(thread_id: str, ticket_id: str, name: str, repo: Path = typer.Option(Path("."))):
    """Run a named protected-policy tool against a completed ticket in rootless Podman."""
    import json
    from thread_sdlc.orchestrator.engine import Workflow

    receipt = Workflow(repo.resolve()).sandbox_tool(thread_id, ticket_id, name)
    typer.echo(json.dumps(receipt))
    if receipt["outcome"] != "passed":
        raise typer.Exit(1)


@app.command("merge")
def merge_command(ticket_id: str, expected_head: str = typer.Option(...), expected_base: str = typer.Option(...), repo: Path = typer.Option(Path("."))):
    """Human authorization for merging the reviewed commit into its reviewed base."""
    from thread_sdlc.orchestrator.engine import Workflow
    typer.echo(Workflow(repo.resolve()).merge(ticket_id, expected_head, expected_base))


@app.command("ui")
def ui_command(repo: Path = typer.Option(Path(".")), port: int | None = typer.Option(None, min=0,max=65535)):
    """Launch the local browser review service."""
    import secrets
    import socket
    import uvicorn
    from thread_sdlc.config.loader import load_thread_config
    from thread_sdlc.ui.api import create_app
    requested = load_thread_config(repo).ui_port if port is None else port
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", requested))
        actual = listener.getsockname()[1]
        token = secrets.token_urlsafe(32)
        server = uvicorn.Server(uvicorn.Config(create_app(repo.resolve(), token, actual), access_log=False))
        typer.echo(f"Open http://127.0.0.1:{actual}/?token={token}")
        server.run(sockets=[listener])
