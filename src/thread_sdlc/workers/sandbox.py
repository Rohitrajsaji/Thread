"""Isolated, named tool jobs on a trusted Linux runner."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from uuid import uuid4

from thread_sdlc.config.models import SandboxTool


def run_tool(root: Path, revision: str, tool: SandboxTool, assignment: dict | None = None) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
        raise ValueError("Expected an immutable commit ID")
    podman = shutil.which("podman")
    if not podman or os.geteuid() == 0:
        raise RuntimeError("Rootless Podman on a dedicated unprivileged runner is required")
    engine = [podman, "--remote=false"]
    info = subprocess.check_output(engine + ["info", "--format", "json"], cwd="/", timeout=15)
    if json.loads(info).get("host", {}).get("security", {}).get("rootless") is not True:
        raise RuntimeError("Podman must report rootless operation")
    name = "thread-tool-" + uuid4().hex
    # The only input channel is a tar stream of approved paths from the immutable Git tree.
    argv = engine + [
        "run", "--rm", "--name", name, "--pull=never", "--network=none", "--http-proxy=false",
        "--cap-drop=all", "--security-opt=no-new-privileges", "--read-only", "--read-only-tmpfs=false",
        "--image-volume=ignore", "--user=65534:65534", "--pids-limit=64", "--memory=512m",
        "--memory-swap=512m", "--cpus=1", "--log-driver=none", "--timeout", str(tool.timeout_seconds),
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=128m,mode=1777", "--workdir=/tmp",
        "--entrypoint=/bin/sh", "-i", tool.image, "-ec",
        'mkdir work && cd work && tar -xf - && exec "$@"', "thread-tool", *tool.argv,
    ]
    if tool.kind == "review_agent":
        if assignment is None:
            raise ValueError("Review agent requires a controller-issued assignment")
        packet = json.dumps(assignment, separators=(",", ":"))
        if len(packet.encode()) > 16384:
            raise ValueError("Review assignment exceeds the context budget")
        argv[argv.index("--entrypoint=/bin/sh"):argv.index("--entrypoint=/bin/sh")] = [
            "--env", "THREAD_REVIEW_ASSIGNMENT=" + packet,
        ]
    with subprocess.Popen(["git", "--literal-pathspecs", "archive", "--format=tar", revision,
                           "--", *tool.inputs], cwd=root, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as archive:
        try:
            status = subprocess.run(argv, cwd="/", stdin=archive.stdout, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=tool.timeout_seconds + 20)
            archive.stdout.close()
            return "passed" if archive.wait(timeout=5) == 0 and status.returncode == 0 else "failed"
        finally:
            archive.kill()
            subprocess.run(engine + ["rm", "-f", "--ignore", name], cwd="/", check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
