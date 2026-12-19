# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""The single serialized writer for the protocol stream."""

import asyncio
import sys
from typing import Protocol


class ByteStream(Protocol):
    """The part of a binary stream the writer needs."""

    def write(self, data: bytes, /) -> object:
        """Write bytes."""

    def flush(self) -> None:
        """Flush buffered bytes."""


class MessageWriter(Protocol):
    """Anything that can write one JSON-RPC message."""

    async def write(self, message: bytes) -> None:
        """Write one message."""


class StdoutWriter:
    """Write newline-terminated messages, one at a time, flushing each."""

    def __init__(self, stream: ByteStream) -> None:
        self._stream = stream
        self._lock = asyncio.Lock()

    @classmethod
    def capture(cls) -> "StdoutWriter":
        """Take over the real stdout and point ``sys.stdout`` at stderr."""
        stream = sys.stdout.buffer
        sys.stdout = sys.stderr
        return cls(stream)

    async def write(self, message: bytes) -> None:
        """Write ``message`` followed by a newline and flush."""
        async with self._lock:
            await asyncio.to_thread(self._write_line, message + b"\n")

    def _write_line(self, line: bytes) -> None:
        self._stream.write(line)
        self._stream.flush()
