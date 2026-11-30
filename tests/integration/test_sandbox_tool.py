import os
import subprocess

import pytest
from pydantic import ValidationError

from thread_sdlc.config.models import SandboxTool
from thread_sdlc.workers.sandbox import run_tool


def spec(**overrides):
    return SandboxTool.model_validate(dict(
        image="localhost/test@sha256:" + "a"*64, roles=["backend"],
        inputs=["app"], argv=["/bin/true"],
    ) | overrides)


@pytest.mark.parametrize("change", [
    {"image": "localhost/test:latest"}, {"inputs": ["../private"]},
    {"inputs": [".git"]}, {"inputs": ["app/*"]}, {"argv": ["relative"]},
])
def test_invalid_tool(change):
    with pytest.raises(ValidationError):
        spec(**change)


def test_missing_runtime_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(RuntimeError, match="Rootless"):
        run_tool(tmp_path, "a"*40, spec())


@pytest.mark.skipif(not os.environ.get("THREAD_TEST_IMAGE"), reason="requires provisioned rootless runner")
def test_isolated_committed_inputs(tmp_path):
    image = os.environ["THREAD_TEST_IMAGE"]
    for args in [["init", "-q"], ["config", "user.name", "Test"], ["config", "user.email", "test@example.test"]]:
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    (tmp_path / "app").mkdir()
    (tmp_path / "app/value").write_text("committed")
    (tmp_path / "private").write_text("excluded")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture"], cwd=tmp_path, check=True)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True).strip()
    (tmp_path / "app/value").write_text("uncommitted")
    check = 'test "$(cat app/value)" = committed && test ! -e private && test ! -e .git && test "$(id -u)" = 65534'
    assert run_tool(tmp_path, head, spec(image=image, argv=["/bin/sh", "-ec", check])) == "passed"
    assert run_tool(tmp_path, head, spec(image=image, argv=["/bin/false"])) == "failed"
    agent_check = '/bin/test -n "$THREAD_REVIEW_ASSIGNMENT"'
    agent = spec(kind="review_agent", image=image, argv=["/bin/sh", "-ec", agent_check])
    assert run_tool(tmp_path, head, agent, {"ticket_id": "review"}) == "passed"
