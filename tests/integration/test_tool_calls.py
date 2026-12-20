# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import pytest

from fakes import (
    FakeEvent,
    FakeSession,
    Harness,
    delta,
    error,
    idle,
    prompt_params,
    tool_complete,
    tool_start,
)


def closings(harness: Harness) -> dict[str, list[str]]:
    closed: dict[str, list[str]] = {}
    for chunk in harness.writer.chunks():
        if chunk["type"] == "tool_call_update":
            closed.setdefault(chunk["toolCallId"], []).append(chunk["status"])
    return closed


async def replay(script: list[FakeEvent]) -> Harness:
    harness = Harness(FakeSession(script=script))
    session_id = await harness.new_session()
    await harness.call("session/prompt", prompt_params(session_id))
    return harness


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        pytest.param(
            [tool_start("a"), tool_complete("a"), idle()],
            {"a": ["completed"]},
            id="normal",
        ),
        pytest.param(
            [tool_start("a"), tool_complete("a", success=False), idle()],
            {"a": ["failed"]},
            id="failed-tool",
        ),
        pytest.param(
            [tool_start("a"), delta("x"), idle()],
            {"a": ["completed"]},
            id="missing-completion",
        ),
        pytest.param(
            [tool_start("a"), tool_complete("a"), tool_complete("a"), idle()],
            {"a": ["completed"]},
            id="duplicate-completion",
        ),
        pytest.param(
            [tool_start("a"), tool_start("b"), tool_complete("a"), error()],
            {"a": ["completed"], "b": ["failed"]},
            id="error-ended",
        ),
    ],
)
async def test_every_tool_call_is_closed_exactly_once(
    script: list[FakeEvent], expected: dict[str, list[str]]
) -> None:
    harness = await replay(script)

    assert closings(harness) == expected
    types = harness.writer.chunk_types()
    last_update = max(i for i, t in enumerate(types) if t == "tool_call_update")
    assert last_update < types.index("result")


async def test_failed_send_closes_nothing() -> None:
    harness = Harness(FakeSession(send_error=RuntimeError("x")))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    assert closings(harness) == {}
