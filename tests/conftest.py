# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Shared fixtures; subprocess tests run the real console script."""

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

SCRIPT = "archon-provider-github-copilot"


class ProviderProcess:
    """A running provider with helpers for line-oriented JSON-RPC."""

    def __init__(self, process: subprocess.Popen[bytes]) -> None:
        self.process = process
        self._lines: queue.Queue[bytes | None] = queue.Queue()
        self.stderr_data = b""
        threading.Thread(target=self._pump_stdout, daemon=True).start()
        threading.Thread(target=self._pump_stderr, daemon=True).start()

    def _pump_stdout(self) -> None:
        assert self.process.stdout is not None
        for line in self.process.stdout:
            self._lines.put(line)
        self._lines.put(None)

    def _pump_stderr(self) -> None:
        assert self.process.stderr is not None
        self.stderr_data = self.process.stderr.read()

    def send_raw(self, data: bytes) -> None:
        """Write raw bytes to the provider's stdin."""
        assert self.process.stdin is not None
        self.process.stdin.write(data)
        self.process.stdin.flush()

    def send(self, message: dict[str, Any]) -> None:
        """Send one JSON-RPC message line."""
        self.send_raw(json.dumps(message).encode() + b"\n")

    def read_line(self, timeout: float = 10) -> bytes | None:
        """Return the next stdout line, or None at end of stream."""
        return self._lines.get(timeout=timeout)

    def read_message(self, *, skip_logs: bool = True) -> dict[str, Any]:
        """Return the next JSON message, skipping ``_archon/log`` by default."""
        while True:
            line = self.read_line()
            assert line is not None, "provider closed stdout"
            message: dict[str, Any] = json.loads(line)
            if skip_logs and message.get("method") == "_archon/log":
                continue
            return message

    def close_stdin(self) -> None:
        """Close the provider's stdin."""
        assert self.process.stdin is not None
        self.process.stdin.close()

    def read_all_stdout(self) -> list[bytes]:
        """Drain stdout until the provider closes it."""
        lines = []
        while (line := self.read_line()) is not None:
            lines.append(line)
        return lines


SpawnProvider = Callable[..., ProviderProcess]


def _script_path() -> str:
    scripts = Path(sys.executable).parent
    found = shutil.which(SCRIPT, path=str(scripts))
    assert found, f"{SCRIPT} is not installed; run uv sync"
    return found


@pytest.fixture
def spawn_provider() -> Iterator[SpawnProvider]:
    """Start the provider console script with piped binary stdio."""
    started: list[ProviderProcess] = []

    def spawn(env: dict[str, str] | None = None) -> ProviderProcess:
        process = subprocess.Popen(
            [_script_path()],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**os.environ, **(env or {})},
        )
        provider = ProviderProcess(process)
        started.append(provider)
        return provider

    yield spawn
    for provider in started:
        if provider.process.poll() is None:
            provider.process.kill()
        provider.process.wait()
        for stream in (provider.process.stdin, provider.process.stdout):
            if stream is not None:
                stream.close()
