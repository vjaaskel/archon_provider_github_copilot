# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio
from typing import Any

from fakes import (
    FakeSession,
    Harness,
    delta,
    error,
    event,
    idle,
    prompt_params,
    thought,
    tool_complete,
    tool_start,
    usage,
)
from schema_helpers import load_schema


async def test_file_writing_turn_streams_in_order_then_result_then_settled() -> None:
    session = FakeSession(
        script=[
            thought("plan"),
            tool_start("t1", "write_file"),
            tool_complete("t1"),
            event("session.compaction_start"),
            event("session.compaction_complete", success=True),
            event("session.warning", warning_type="w", message="careful"),
            delta("Wrote "),
            delta("it."),
            idle(),
        ]
    )
    harness = Harness(session)
    session_id = await harness.new_session()

    response = await harness.call("session/prompt", prompt_params(session_id), 9)

    assert response == {"jsonrpc": "2.0", "id": 9, "result": {"stopReason": "end_turn"}}
    assert harness.writer.chunk_types() == [
        "agent_thought_chunk",
        "tool_call",
        "tool_call_update",
        "compaction",
        "compaction",
        "warning",
        "agent_message_chunk",
        "result",
        "settled",
    ]
    message = next(
        c for c in harness.writer.chunks() if c["type"] == "agent_message_chunk"
    )
    assert message["text"] == "Wrote it."
    result = harness.writer.chunks()[-2]
    assert result["text"] == "Wrote it."
    assert result["sessionId"] == session_id
    assert "isError" not in result
    assert session.prompts == ["do it"]


async def test_notifications_validate_against_the_pinned_schema() -> None:
    harness = Harness(FakeSession(script=[delta("x"), idle()]))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    validator = load_schema("ProviderChunkNotification")
    for message in harness.writer.messages:
        assert message["method"] == "_archon/chunk"
        validator.validate(message["params"])
        assert message["params"]["sessionId"] == session_id


async def test_turns_share_one_copilot_session() -> None:
    session = FakeSession()
    harness = Harness(session)
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id, "one"))
    await harness.call("session/prompt", prompt_params(session_id, "two"), 2)

    assert session.prompts == ["one", "two"]
    assert len(harness.client.create_calls) == 1
    assert harness.writer.chunk_types().count("result") == 2


async def test_unknown_session_is_invalid_params() -> None:
    response = await Harness().call("session/prompt", prompt_params("nope"))

    assert response["error"]["code"] == -32602


async def test_failed_send_yields_error_result_without_leaking() -> None:
    harness = Harness(FakeSession(send_error=RuntimeError("SECRET-PROMPT")))
    session_id = await harness.new_session()

    response = await harness.call("session/prompt", prompt_params(session_id))

    assert response["result"] == {"stopReason": "end_turn"}
    result = harness.writer.chunks()[-2]
    assert result["isError"] is True
    assert result["text"] == ""
    assert "SECRET-PROMPT" not in str(harness.writer.messages)
    assert harness.writer.chunk_types() == ["result", "settled"]


async def test_session_error_ends_turn_with_error_result() -> None:
    harness = Harness(FakeSession(script=[delta("partial"), error("x")]))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    result = harness.writer.chunks()[-2]
    assert result["isError"] is True
    assert result["text"] == "partial"


async def test_no_final_message_gives_empty_text_and_unknown_events_are_ignored() -> (
    None
):
    harness = Harness(FakeSession(script=[event("brand.new_kind"), idle()]))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    assert harness.writer.chunks()[0]["text"] == ""
    assert harness.writer.chunk_types() == ["result", "settled"]


async def test_prompt_during_a_running_turn_is_rejected() -> None:
    gate = asyncio.Event()

    async def hold(session: FakeSession) -> None:
        await gate.wait()
        session.emit(idle())

    harness = Harness(FakeSession(on_send=hold))
    session_id = await harness.new_session()
    first = asyncio.create_task(
        harness.call("session/prompt", prompt_params(session_id))
    )
    await asyncio.sleep(0.05)

    second = await harness.call("session/prompt", prompt_params(session_id), 2)
    gate.set()
    await first

    assert second["error"]["code"] == -32602


async def test_turn_with_tool_loop_reports_summed_tokens_without_cost() -> None:
    harness = Harness(
        FakeSession(
            script=[
                usage(10, 2),
                tool_start("t1"),
                tool_complete("t1"),
                usage(20, 3, cache_read_tokens=5),
                delta("ok"),
                idle(),
            ]
        )
    )
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    results = [c for c in harness.writer.chunks() if c["type"] == "result"]
    assert len(results) == 1
    assert results[0]["tokens"]["input"] == 30
    assert results[0]["tokens"]["output"] == 5
    assert results[0]["tokens"]["cacheRead"] == 5
    assert "cost" not in results[0]
    assert "cost" not in results[0]["tokens"]


async def test_each_failure_class_yields_one_valid_error_result() -> None:
    cases: dict[str, dict[str, Any]] = {
        "auth": {"error_type": "authentication"},
        "quota_exhausted": {"error_type": "quota"},
        "rate_limited": {"error_type": "rate_limit", "retry_after_ms": 500},
        "misconfigured": {"error_type": "configuration"},
        "unknown": {"error_type": "query", "status_code": 413},
    }
    validator = load_schema("ProviderChunkNotification")
    for expected, kwargs in cases.items():
        harness = Harness(
            FakeSession(script=[tool_start("t"), usage(4, 1), error(**kwargs)])
        )
        session_id = await harness.new_session()

        await harness.call("session/prompt", prompt_params(session_id))

        results = [c for c in harness.writer.chunks() if c["type"] == "result"]
        assert len(results) == 1
        assert results[0]["isError"] is True
        assert results[0]["failure"]["class"] == expected
        assert results[0]["tokens"]["input"] == 4
        assert harness.writer.chunks()[1]["status"] == "failed"
        for message in harness.writer.messages:
            validator.validate(message["params"])


async def test_failed_send_is_transient_and_error_message_not_leaked() -> None:
    harness = Harness(FakeSession(send_error=RuntimeError("SECRET-PROMPT")))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    failure = harness.writer.chunks()[-2]["failure"]
    assert failure == {"class": "transient", "evidence": "stream_ended_without_result"}


async def test_error_message_never_reaches_the_result() -> None:
    harness = Harness(FakeSession(script=[error("SECRET-MESSAGE")]))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    assert "SECRET-MESSAGE" not in str(harness.writer.messages)
