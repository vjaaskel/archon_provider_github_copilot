# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

from fakes import FakeSession, Harness, delta, idle, prompt_params, tool_start

PROMPT_SENTINEL = "PROMPT-SENTINEL-93c1"
TOKEN_SENTINEL = "TOKEN-SENTINEL-77d2"


class CapturingLog:
    def __init__(self) -> None:
        self.events: list[Any] = []

    async def emit(self, level: Any, event: Any) -> None:  # noqa: ANN401
        self.events.append((level, event))


async def test_prompt_and_credentials_never_reach_logs_or_failure_output() -> None:
    harness = Harness(FakeSession(send_error=RuntimeError(PROMPT_SENTINEL)))
    log = CapturingLog()
    harness.dispatcher._log = log  # noqa: SLF001
    session_id = await harness.new_session(env={"SECRET": TOKEN_SENTINEL})

    await harness.call("session/prompt", prompt_params(session_id, PROMPT_SENTINEL))

    logged = str(log.events)
    streamed = str(harness.writer.messages)
    assert PROMPT_SENTINEL not in logged
    assert TOKEN_SENTINEL not in logged
    assert PROMPT_SENTINEL not in streamed
    assert TOKEN_SENTINEL not in streamed


async def test_stream_contains_only_chunk_notifications_and_the_response() -> None:
    harness = Harness(FakeSession(script=[tool_start("a"), delta("x"), idle()]))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    assert {m["method"] for m in harness.writer.messages} == {"_archon/chunk"}
