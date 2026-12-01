"""Shell entry points for managed Thread workflows across coding assistants."""
import asyncio
import json
from pathlib import Path

import typer

from thread_sdlc.compiler.engine import apply
from thread_sdlc.orchestrator.engine import Workflow

flow = typer.Typer(help="Operate the managed engine from an approved assistant terminal.")


def emit(record):
    typer.echo(json.dumps(record, indent=2, default=str))


@flow.command()
def init(repo: Path = typer.Option(Path(".")), dry_run: bool = False):
    """Initialize engine configuration and the four native assistant instructions."""
    typer.echo(apply(repo, engine_profile=True, preview=dry_run))


@flow.command()
def start(request: str, repo: Path = typer.Option(Path("."))):
    """Create a persistent thread and return its ID, base revision and risk track."""
    emit(Workflow(repo.resolve()).start_or_resume(request=request))


@flow.command()
def status(thread_id: str, repo: Path = typer.Option(Path("."))):
    """Read the current state, outstanding reviews and verification records."""
    emit(Workflow(repo.resolve()).status(thread_id))


@flow.command()
def plan(thread_id: str, tickets: Path, repo: Path = typer.Option(Path("."))):
    """Submit a JSON array of tickets with id, title, role, paths and depends_on."""
    data = json.loads(tickets.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise typer.BadParameter("Expected a JSON array of tickets")
    emit(Workflow(repo.resolve()).plan_tickets(thread_id, data))


@flow.command()
def checkpoint(thread_id: str, stage: str, document: Path, repo: Path = typer.Option(Path("."))):
    """Save a spec, plan or diff for review."""
    emit(Workflow(repo.resolve()).save_checkpoint(thread_id, stage, document.read_text(encoding="utf-8")))


@flow.command()
def dispatch(thread_id: str, ticket_id: str, instructions: str, repo: Path = typer.Option(Path("."))):
    """Dispatch using the repository's configured worker and existing engine gates."""
    engine = Workflow(repo.resolve())
    emit(asyncio.run(engine.dispatch_worker(thread_id, ticket_id, instructions)))


@flow.command()
def verify(thread_id: str, ticket_id: str = typer.Option(None), repo: Path = typer.Option(Path("."))):
    """Record verification against the current ticket or thread."""
    emit(Workflow(repo.resolve()).verify(thread_id, ticket_id))


@flow.command()
def complete(thread_id: str, repo: Path = typer.Option(Path("."))):
    """Complete a run when its governance checks allow completion."""
    emit(Workflow(repo.resolve()).complete(thread_id))


@flow.command()
def submit(thread_id: str, ticket_id: str, commit: str, repo: Path = typer.Option(Path("."))):
    """Submit a single assistant-authored commit for a host-adapter ticket."""
    engine = Workflow(repo.resolve())
    emit(asyncio.run(engine.dispatch_worker(thread_id, ticket_id, "", host_commit=commit)))


@flow.command()
def assignment(thread_id: str, ticket_id: str, repo: Path = typer.Option(Path("."))):
    """Get the approved ticket, dependency handoff and exact parent for a host proposal."""
    emit(Workflow(repo.resolve()).host_assignment(thread_id, ticket_id))
