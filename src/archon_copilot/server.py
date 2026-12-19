# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""The asyncio serve loop."""

import asyncio
import sys
from collections.abc import Awaitable, Callable
from typing import Any

from archon_copilot.credentials import CopilotClientLike
from archon_copilot.dispatch import Dispatcher
from archon_copilot.framing import (
    Eof,
    FrameResult,
    Message,
    Oversized,
    start_reader_thread,
)
from archon_copilot.logging import LogEmitter
from archon_copilot.writer import MessageWriter, StdoutWriter

Handler = Callable[[Message | Oversized], Awaitable[bytes | None]]


def create_copilot_client(*args: Any, **kwargs: Any) -> CopilotClientLike:  # noqa: ANN401
    """Create a real SDK client; the SDK import is slow, so it is deferred."""
    from copilot import CopilotClient  # noqa: PLC0415

    client: CopilotClientLike = CopilotClient(*args, **kwargs)
    return client


async def serve(
    frames: "asyncio.Queue[FrameResult]",
    writer: MessageWriter,
    handle: Handler,
) -> None:
    """Handle frames until end of input; pending writes finish before return."""
    while True:
        frame = await frames.get()
        if isinstance(frame, Eof):
            return
        response = await handle(frame)
        if response is not None:
            await writer.write(response)


async def run() -> int:
    """Run the provider on the process's stdin and stdout."""
    writer = StdoutWriter.capture()
    loop = asyncio.get_running_loop()
    frames: asyncio.Queue[FrameResult] = asyncio.Queue()
    start_reader_thread(sys.stdin.buffer, loop, frames)
    dispatcher = Dispatcher(LogEmitter(writer), create_copilot_client)
    await serve(frames, writer, dispatcher.handle)
    return 0
