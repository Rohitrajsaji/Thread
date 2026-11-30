from pathlib import Path

import pytest
from typer.testing import CliRunner

from thread_sdlc.cli.main import app


def snapshot(repo):
    return {p.relative_to(repo).as_posix(): p.read_bytes() for p in repo.rglob("*") if p.is_file()}


def test_copy_ready_export(tmp_path: Path):
    runner = CliRunner()
    target = tmp_path / "stage"
    args = ["export", "--repo", str(target)]
    assert runner.invoke(app, [*args, "--dry-run"]).exit_code == 0
    assert runner.invoke(app, [*args, "--check"]).exit_code == 1
    assert not target.exists()

    result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    source = Path(__file__).resolve().parents[2] / "src/thread_sdlc/compiler/templates/portable"
    files = snapshot(target)
    assert files == snapshot(source)
    assert set(files) == {
        "AGENTS.md", "CLAUDE.md", ".cursor/rules/thread.mdc", ".github/copilot-instructions.md", ".thread/portable/project.json",
        ".thread/portable/workflow.md", ".thread/portable/context.md",
    }
    assert runner.invoke(app, [*args, "--check"]).exit_code == 0


def test_upgrade_keeps_client_configuration_and_text(tmp_path: Path):
    args = ["export", "--repo", str(tmp_path)]
    runner = CliRunner()
    assert runner.invoke(app, args).exit_code == 0
    profile = tmp_path / ".thread/portable/project.json"
    profile.write_bytes(b'{"delivery":"plan-only","source_roots":["app"]}\r\n')
    instructions = tmp_path / ".github/copilot-instructions.md"
    before = instructions.read_bytes()
    custom = b"Team prefix\r\n" + before.replace(b"\n", b"\r\n") + b"Team suffix"
    instructions.write_bytes(custom.replace(b"For repository development tasks", b"Obsolete wording"))
    existing = tmp_path / ".vscode/mcp.json"
    existing.parent.mkdir()
    existing.write_bytes(b'{"servers":{}}\n')
    assert runner.invoke(app, [*args, "--check"]).exit_code == 1
    assert runner.invoke(app, args).exit_code == 0
    assert instructions.read_bytes() == custom
    assert profile.read_bytes() == b'{"delivery":"plan-only","source_roots":["app"]}\r\n'
    assert existing.read_bytes() == b'{"servers":{}}\n'
    assert runner.invoke(app, [*args, "--check"]).exit_code == 0


@pytest.mark.parametrize("problem", ["symlink", "markers"])
def test_rejects_unsafe_export_before_writing(tmp_path: Path, problem: str):
    target = tmp_path / "repo"
    target.mkdir()
    if problem == "symlink":
        (target / ".thread").symlink_to(tmp_path, target_is_directory=True)
    else:
        (target / ".github").mkdir()
        (target / ".github/copilot-instructions.md").write_text("<!-- thread:managed:start -->")
    result = CliRunner().invoke(app, ["export", "--repo", str(target)])
    assert result.exit_code != 0
    assert not (target / "AGENTS.md").exists()
    assert not (tmp_path / "portable").exists()
