# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from collections.abc import Callable
from itertools import count

from fakes import FakeSession, Harness, idle, prompt_params, tool_output, tool_start


def long_shell_harness(clock: Callable[[], float]) -> Harness:
    async def run_shell(session: FakeSession) -> None:
        session.emit(tool_start("sh"), tool_output("sh"), idle())

    return Harness(FakeSession(on_send=run_shell), clock=clock)


async def test_recent_shell_output_withholds_settled_and_streams_heartbeats() -> None:
    harness = long_shell_harness(lambda: 0.0)
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    types = harness.writer.chunk_types()
    assert "heartbeat" in types
    assert types[-1] == "result"
    assert "settled" not in types


async def test_quiet_shell_allows_settled() -> None:
    ticks = count(step=30.0)
    harness = long_shell_harness(lambda: next(ticks))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    assert harness.writer.chunk_types()[-2:] == ["result", "settled"]
