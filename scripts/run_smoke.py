# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Run the smoke workflow against a real Archon and Copilot login.

The run is cancelled during the long turn and then resumed, because a workflow
cannot cancel itself. This consumes Copilot tokens, so it is run locally only.
"""

# ruff: noqa: T201, TRY003, EM102

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

WORKFLOW = "smoke-github-copilot"
PROJECT_PREFIX = "archon-copilot-smoke"
SOURCE = Path(__file__).resolve().parents[1] / "smoke" / f"{WORKFLOW}.yaml"
MARKER = "long-turn.marker"
TIMEOUT_SECONDS = 600.0
POLL_SECONDS = 1.0
LONG_TURN_GRACE_SECONDS = 8.0


class SmokeError(Exception):
    """A smoke step failed."""


def _archon(
    archon: str, args: list[str], env: dict[str, str], *, check: bool = True
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [archon, *args], capture_output=True, text=True, env=env, check=False
    )
    if check and result.returncode != 0:
        raise SmokeError(
            f"archon {' '.join(args)} failed:\n{result.stdout}{result.stderr}"
        )
    return result


def _git(repo: Path, *args: str) -> None:
    identity = ["-c", "user.name=Smoke", "-c", "user.email=smoke@example.com"]
    subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True)  # noqa: S607


def _json(text: str) -> Any:  # noqa: ANN401
    # Logs go to stderr, so stdout is the JSON payload.
    return json.loads(text.strip())


def _wait(
    what: str, read: Callable[[], object], timeout: float = TIMEOUT_SECONDS
) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = read()
        if value:
            return str(value)
        time.sleep(POLL_SECONDS)
    raise SmokeError(f"timed out waiting for {what}")


def run_smoke(archon: str) -> None:
    """Start, cancel, resume and verify the smoke workflow.

    Args:
        archon: Archon CLI executable.

    Raises:
        SmokeError: If any step fails.
    """
    with tempfile.TemporaryDirectory(prefix="archon-copilot-smoke-") as tmp:
        root = Path(tmp)
        repo = root / f"smoke-{root.name[-8:]}"
        smoke_dir = root / "state"
        workflows = repo / ".archon" / "workflows"
        workflows.mkdir(parents=True)
        smoke_dir.mkdir()
        shutil.copy(SOURCE, workflows / SOURCE.name)
        _git(repo, "init", "-q", ".")
        _git(repo, "commit", "-q", "--allow-empty", "-m", "init")

        # A fresh path needs a fresh project name.
        project = f"{PROJECT_PREFIX}-{root.name[-8:]}"
        env = {**os.environ, "SMOKE_DIR": str(smoke_dir)}
        _archon(
            archon,
            ["project", "add", "--path", str(repo), "--name", project],
            env,
        )

        print("step 1: start run")
        _archon(
            archon,
            [
                *("workflow", "run", "--workflow", WORKFLOW, "--project", project),
                *("--cwd", str(repo), "--no-follow"),
            ],
            env,
        )

        def find_run(exclude: str | None = None) -> str | None:
            runs = _json(_archon(archon, ["workflow", "runs", "--json"], env).stdout)[
                "runs"
            ]
            for run in runs:
                named = run.get("workflow_name", run.get("workflowName")) == WORKFLOW
                if named and run["id"] != exclude:
                    return str(run["id"])
            return None

        run_id = _wait("run to be recorded", find_run, 60)

        print("step 2: wait for the long turn, then cancel")

        def marker_or_failure() -> bool:
            run = _json(
                _archon(archon, ["workflow", "get", run_id, "--json"], env).stdout
            )
            if run.get("status") in {"failed", "cancelled"}:
                raise SmokeError(f"run ended early: {run.get('status')}")
            return (smoke_dir / MARKER).exists()

        _wait("long turn to start", marker_or_failure)
        time.sleep(LONG_TURN_GRACE_SECONDS)
        _archon(archon, ["workflow", "cancel", "--run", run_id, "--json"], env)

        # A cancelled run cannot be resumed; restart continues from its record.
        print("step 3: restart the cancelled run")
        _archon(
            archon, ["workflow", "restart", "--run", run_id, "--cwd", str(repo)], env
        )
        new_run_id = _wait(
            "restarted run to be recorded", lambda: find_run(exclude=run_id), 60
        )

        def final_status() -> str | None:
            run = _json(
                _archon(archon, ["workflow", "get", new_run_id, "--json"], env).stdout
            )
            status = str(run.get("status", ""))
            return status if status in {"completed", "failed", "cancelled"} else None

        status = _wait("resumed run to finish", final_status)
        if status != "completed":
            raise SmokeError(f"resumed run ended with status {status}")
        print("smoke test passed")


def main() -> int:
    """Run the smoke test; return a non-zero exit code on any failed step."""
    archon = os.environ.get("ARCHON_CLI", "archon")
    if shutil.which(archon) is None:
        print(f"Archon CLI not found: {archon} (set ARCHON_CLI)", file=sys.stderr)
        return 2
    try:
        run_smoke(archon)
    except SmokeError as error:
        print(f"smoke test FAILED: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
