# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio

from archon_copilot.writer import StdoutWriter


class RecordingStream:
    def __init__(self) -> None:
        self.events: list[tuple[str, bytes]] = []

    def write(self, data: bytes) -> int:
        self.events.append(("write", data))
        return len(data)

    def flush(self) -> None:
        self.events.append(("flush", b""))


async def test_message_is_written_with_newline_and_flushed() -> None:
    stream = RecordingStream()

    await StdoutWriter(stream).write(b'{"a":1}')

    assert stream.events == [("write", b'{"a":1}\n'), ("flush", b"")]


async def test_concurrent_writes_never_interleave() -> None:
    stream = RecordingStream()
    writer = StdoutWriter(stream)
    messages = [b'{"n":%d}' % n for n in range(50)]

    await asyncio.gather(*(writer.write(m) for m in messages))

    kinds = [kind for kind, _ in stream.events]
    assert kinds == ["write", "flush"] * 50
    written = sorted(data for kind, data in stream.events if kind == "write")
    assert written == sorted(m + b"\n" for m in messages)
