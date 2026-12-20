# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import subprocess
import time
from types import SimpleNamespace

from archon_copilot.procs import find_descendants, runtime_pid, terminate_descendants
from proc_helpers import PYTHON, SLEEPER, pid_alive, start_runtime, stop_runtime


def test_terminate_descendants_kills_children_but_not_the_runtime() -> None:
    runtime, child_pid = start_runtime()
    try:
        assert find_descendants(runtime.pid) == [child_pid]
        assert terminate_descendants(runtime.pid) == 1

        deadline = time.monotonic() + 5
        while pid_alive(child_pid) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not pid_alive(child_pid)
        assert runtime.poll() is None
    finally:
        stop_runtime(runtime)


def test_terminate_descendants_without_children_is_a_noop() -> None:
    process = subprocess.Popen([PYTHON, "-c", SLEEPER])
    try:
        assert terminate_descendants(process.pid) == 0
        assert process.poll() is None
    finally:
        process.kill()
        process.wait()


def test_runtime_pid_reads_the_sdk_process() -> None:
    assert runtime_pid(SimpleNamespace(_cli_process=SimpleNamespace(pid=42))) == 42
    assert runtime_pid(SimpleNamespace(_cli_process=None)) is None
    assert runtime_pid(object()) is None
