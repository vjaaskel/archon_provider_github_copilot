# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

from archon_copilot.structured import ValidationOutcome
from archon_copilot.turn import ACTIVITY_WINDOW_SECONDS, Turn
from fakes import (
    FakeEvent,
    delta,
    error,
    event,
    tool_complete,
    tool_output,
    tool_progress,
    tool_start,
    usage,
)


def feed(turn: Turn, *events: FakeEvent, now: float = 0.0) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for item in events:
        chunks.extend(
            chunk.model_dump(mode="json", by_alias=True, exclude_none=True)
            for chunk in turn.process(item, now)
        )
    return chunks


def result(turn: Turn) -> dict[str, Any]:
    return turn.build_result().model_dump(mode="json", by_alias=True, exclude_none=True)


def test_text_accumulates_into_result() -> None:
    turn = Turn("s")

    feed(turn, delta("hel"), delta("lo"))

    assert result(turn) == {
        "type": "result",
        "sessionId": "s",
        "text": "hello",
        "stopReason": "end_turn",
        "tokensUnknown": True,
    }


def test_result_text_is_empty_without_assistant_text() -> None:
    assert result(Turn("s"))["text"] == ""


def test_session_error_sets_error_flag() -> None:
    turn = Turn("s")

    feed(turn, error())

    assert result(turn)["isError"] is True
    assert turn.errored is True
    assert result(turn)["failure"]["class"] == "unknown"
    assert "isError" not in result(Turn("s"))


def test_first_failure_is_kept() -> None:
    turn = Turn("s")

    feed(turn, error(error_type="rate_limit"), error(error_type="authentication"))

    assert result(turn)["failure"]["class"] == "rate_limited"


def test_cancelled_turn_has_no_failure() -> None:
    turn = Turn("s")
    turn.cancelled = True

    assert "failure" not in result(turn)


def test_usage_is_summed_and_kept_on_failed_turn() -> None:
    turn = Turn("s")

    chunks = feed(turn, usage(1, 2), usage(3, 4), error())

    assert chunks == []
    out = result(turn)
    assert out["tokens"]["input"] == 4
    assert out["tokens"]["output"] == 6
    assert "cost" not in out
    assert out["isError"] is True


def test_tokens_unknown_without_usage_events() -> None:
    out = result(Turn("s"))

    assert out["tokensUnknown"] is True
    assert "tokens" not in out


def test_cancelled_turn_reports_cancelled_and_never_settles() -> None:
    turn = Turn("s")
    turn.cancelled = True

    assert result(turn)["stopReason"] == "cancelled"
    assert turn.should_settle(100.0) is False


def test_tool_closed_once_and_duplicate_completion_dropped() -> None:
    turn = Turn("s")

    chunks = feed(turn, tool_start("t"), tool_complete("t"), tool_complete("t"))

    assert [c["type"] for c in chunks] == ["tool_call", "tool_call_update"]
    assert turn.close_open_tools("completed") == []


def test_duplicate_start_is_dropped() -> None:
    turn = Turn("s")

    chunks = feed(turn, tool_start("t"), tool_start("t"))

    assert [c["type"] for c in chunks] == ["tool_call"]


def test_open_tools_are_closed_with_the_given_status() -> None:
    turn = Turn("s")
    feed(turn, tool_start("a"), tool_start("b"), tool_complete("a"))

    closing = turn.close_open_tools("failed")

    assert [c.model_dump(exclude_none=True) for c in closing] == [
        {"type": "tool_call_update", "toolCallId": "b", "status": "failed"}
    ]
    assert turn.close_open_tools("failed") == []


def test_output_after_close_or_for_unknown_tool_is_ignored() -> None:
    turn = Turn("s")

    chunks = feed(
        turn,
        tool_output("ghost"),
        tool_start("t"),
        tool_complete("t"),
        tool_progress("t"),
        tool_complete("ghost"),
    )

    assert [c["type"] for c in chunks] == ["tool_call", "tool_call_update"]


def test_progress_while_open_is_heartbeat_and_blocks_settle() -> None:
    turn = Turn("s")

    chunks = feed(turn, tool_start("t"), tool_progress("t"), now=10.0)

    assert [c["type"] for c in chunks] == ["tool_call", "heartbeat"]
    assert turn.should_settle(10.0 + ACTIVITY_WINDOW_SECONDS - 0.1) is False
    assert turn.should_settle(10.0 + ACTIVITY_WINDOW_SECONDS + 0.1) is True


def test_recent_output_blocks_settle_even_after_tool_closed() -> None:
    turn = Turn("s")
    feed(turn, tool_start("t"), tool_output("t"), tool_complete("t"), now=1.0)

    assert turn.should_settle(2.0) is False


def test_turn_without_output_settles() -> None:
    turn = Turn("s")
    feed(turn, tool_start("t"), tool_complete("t"))

    assert turn.should_settle(0.0) is True


def test_unknown_event_is_ignored() -> None:
    assert feed(Turn("s"), event("brand.new_kind")) == []


def test_validated_value_sets_structured_output_and_keeps_fields() -> None:
    turn = Turn("s", resumed=True)
    feed(turn, delta('{"a":1}'), usage(1, 2))

    out = turn.build_result(ValidationOutcome(ok=True, value={"a": 1})).model_dump(
        mode="json", by_alias=True, exclude_none=True
    )

    assert out["structuredOutput"] == {"a": 1}
    assert out["text"] == '{"a":1}'
    assert out["sessionId"] == "s"
    assert out["resumed"] is True
    assert out["tokens"]["input"] == 1
    assert "isError" not in out


def test_success_without_usage_keeps_tokens_unknown() -> None:
    turn = Turn("s")

    out = turn.build_result(ValidationOutcome(ok=True, value=[1])).model_dump(
        mode="json", by_alias=True, exclude_none=True
    )

    assert out["structuredOutput"] == [1]
    assert out["tokensUnknown"] is True


def test_schema_unmet_result_is_a_typed_failure_without_output() -> None:
    turn = Turn("s")
    feed(turn, delta("oops"), usage(1, 2))

    out = turn.build_result(
        ValidationOutcome(ok=False, reason="schema_violation")
    ).model_dump(mode="json", by_alias=True, exclude_none=True)

    assert out["isError"] is True
    assert out["failure"] == {
        "class": "schema_unmet",
        "evidence": "schema_unmet;reason=schema_violation",
    }
    assert out["stopReason"] == "end_turn"
    assert "structuredOutput" not in out
    assert out["tokens"]["input"] == 1
