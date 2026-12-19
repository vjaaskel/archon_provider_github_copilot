# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Bounded newline-delimited framing for the stdio transport."""

import asyncio
import threading
from dataclasses import dataclass
from typing import BinaryIO

MAX_MESSAGE_BYTES = 16 * 1024 * 1024
_READ_CHUNK_BYTES = 64 * 1024


@dataclass(frozen=True)
class Message:
    """One complete, non-blank line (without its newline)."""

    data: bytes


@dataclass(frozen=True)
class Oversized:
    """A line longer than the limit; its remainder was discarded."""


@dataclass(frozen=True)
class Eof:
    """The input stream ended."""


FrameResult = Message | Oversized | Eof


class LineReader:
    """Split a byte stream into lines of at most ``MAX_MESSAGE_BYTES``."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self._discarding = False

    def feed(self, chunk: bytes) -> list[FrameResult]:
        """Consume a chunk and return the frames completed by it."""
        frames: list[FrameResult] = []
        position = 0
        while position < len(chunk):
            newline = chunk.find(b"\n", position)
            end = len(chunk) if newline == -1 else newline
            self._append(chunk[position:end], frames)
            if newline == -1:
                break
            self._end_line(frames)
            position = newline + 1
        return frames

    def finish(self) -> list[FrameResult]:
        """Flush a final unterminated line and signal end of input."""
        frames: list[FrameResult] = []
        self._end_line(frames)
        frames.append(Eof())
        return frames

    def _append(self, part: bytes, frames: list[FrameResult]) -> None:
        if self._discarding:
            return
        self._buffer += part
        if len(self._buffer) > MAX_MESSAGE_BYTES:
            frames.append(Oversized())
            self._buffer.clear()
            self._discarding = True

    def _end_line(self, frames: list[FrameResult]) -> None:
        if self._discarding:
            self._discarding = False
            return
        line = bytes(self._buffer).rstrip(b"\r")
        self._buffer.clear()
        if line.strip():
            frames.append(Message(line))


def start_reader_thread(
    stream: BinaryIO,
    loop: asyncio.AbstractEventLoop,
    queue: "asyncio.Queue[FrameResult]",
) -> threading.Thread:
    """Read ``stream`` on a daemon thread and queue frames on ``loop``."""

    def run() -> None:
        reader = LineReader()
        try:
            while chunk := stream.read1(_READ_CHUNK_BYTES):  # type: ignore[attr-defined]
                for frame in reader.feed(chunk):
                    loop.call_soon_threadsafe(queue.put_nowait, frame)
        except (OSError, ValueError):
            pass
        for frame in reader.finish():
            loop.call_soon_threadsafe(queue.put_nowait, frame)

    thread = threading.Thread(target=run, name="stdin-reader", daemon=True)
    thread.start()
    return thread
