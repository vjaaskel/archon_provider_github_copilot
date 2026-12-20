# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Real processes standing in for the Copilot runtime and a tool it spawned."""

import subprocess
import sys
from pathlib import Path

# The base interpreter avoids the venv launcher, which would add a process layer.
PYTHON = getattr(sys, "_base_executable", sys.executable)
SLEEPER = "import time; time.sleep(60)"
RUNTIME = (
    "import subprocess, time\n"
    f"child = subprocess.Popen([{PYTHON!r}, '-c', {SLEEPER!r}])\n"
    "print(child.pid, flush=True)\n"
    "time.sleep(60)\n"
)


def start_runtime() -> tuple["subprocess.Popen[str]", int]:
    """Start a fake runtime with one long-running child; return the process and pid."""
    runtime = subprocess.Popen(
        [PYTHON, "-c", RUNTIME], stdout=subprocess.PIPE, text=True
    )
    assert runtime.stdout is not None
    return runtime, int(runtime.stdout.readline())


def stop_runtime(runtime: "subprocess.Popen[str]") -> None:
    runtime.kill()
    runtime.wait()
    if runtime.stdout is not None:
        runtime.stdout.close()


def pid_alive(pid: int) -> bool:
    if sys.platform == "win32":
        output = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        return str(pid) in output
    try:
        # A killed child can linger as a zombie until its parent reaps it.
        stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
    except OSError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] != "Z"
