# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

import pytest

from fakes import (
    FakeClient,
    FakeSession,
    Harness,
    delta,
    error,
    idle,
    prompt_params,
    usage,
)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"a": {"type": "integer"}},
    "required": ["a"],
}
FORMAT: dict[str, Any] = {"type": "json_schema", "schema": SCHEMA}
RESPONSE_SENTINEL = "RESPONSE-SENTINEL-5e1f"
PROMPT_SENTINEL = "PROMPT-SENTINEL-2b8a"


def replying(text: str) -> FakeSession:
    return FakeSession(script=[delta(text), usage(3, 4), idle()])


async def prompt(harness: Harness, session_id: str, text: str = "go") -> dict[str, Any]:
    await harness.call("session/prompt", prompt_params(session_id, text))
    return next(c for c in harness.writer.chunks() if c["type"] == "result")


async def test_conforming_response_returns_structured_output() -> None:
    session = replying('{"a": 1}')
    harness = Harness(session)
    session_id = await harness.new_session(outputFormat=FORMAT)

    result = await prompt(harness, session_id)

    assert result["structuredOutput"] == {"a": 1}
    assert result["text"] == '{"a": 1}'
    assert result["sessionId"] == session_id
    assert result["tokens"]["input"] == 3
    assert "isError" not in result
    assert session.response_schemas == [SCHEMA]


async def test_schema_is_passed_on_every_prompt() -> None:
    session = replying('{"a": 1}')
    harness = Harness(session)
    session_id = await harness.new_session(outputFormat=FORMAT)

    await prompt(harness, session_id)
    await prompt(harness, session_id)

    assert session.response_schemas == [SCHEMA, SCHEMA]


async def test_resumed_session_behaves_the_same() -> None:
    session = replying('{"a": 2}')
    client = FakeClient(known_sessions={"old": session})
    harness = Harness(client=client)
    session_id = await harness.new_session(outputFormat=FORMAT, resumeSessionId="old")

    result = await prompt(harness, session_id)

    assert result["structuredOutput"] == {"a": 2}
    assert result["resumed"] is True
    assert session.response_schemas == [SCHEMA]


async def test_without_output_format_nothing_changes() -> None:
    session = replying("plain prose")
    harness = Harness(session)
    session_id = await harness.new_session()

    result = await prompt(harness, session_id)

    assert "structuredOutput" not in result
    assert "isError" not in result
    assert session.response_schemas == [None]


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("sure thing", "not_json"),
        ('```json\n{"a": 1}\n```', "not_json"),
        ('{"a": 1} done', "not_json"),
        ("", "empty"),
        ('{"a": "x"}', "schema_violation"),
        ("{}", "schema_violation"),
    ],
)
async def test_mismatch_gives_typed_failure_without_retry(
    text: str, reason: str
) -> None:
    session = replying(text)
    harness = Harness(session)
    session_id = await harness.new_session(outputFormat=FORMAT)

    result = await prompt(harness, session_id)

    assert result["isError"] is True
    assert result["failure"] == {
        "class": "schema_unmet",
        "evidence": f"schema_unmet;reason={reason}",
    }
    assert result["stopReason"] == "end_turn"
    assert "structuredOutput" not in result
    assert result["tokens"]["input"] == 3
    assert session.send_count == 1


async def test_invalid_schema_fails_without_calling_copilot() -> None:
    session = replying('{"a": 1}')
    harness = Harness(session)
    session_id = await harness.new_session(
        outputFormat={"type": "json_schema", "schema": {"type": "nonsense"}}
    )

    result = await prompt(harness, session_id)

    assert result["failure"]["class"] == "schema_unmet"
    assert result["failure"]["evidence"] == "schema_unmet;reason=schema_invalid"
    assert result["tokensUnknown"] is True
    assert session.send_count == 0


async def test_other_failures_are_reported_unchanged() -> None:
    session = FakeSession(script=[delta("{}"), error(error_type="rate_limit")])
    harness = Harness(session)
    session_id = await harness.new_session(outputFormat=FORMAT)

    result = await prompt(harness, session_id)

    assert result["failure"]["class"] == "rate_limited"
    assert "structuredOutput" not in result


async def test_send_failure_is_reported_unchanged() -> None:
    session = FakeSession(send_error=RuntimeError("boom"))
    harness = Harness(session)
    session_id = await harness.new_session(outputFormat=FORMAT)

    result = await prompt(harness, session_id)

    assert result["failure"]["class"] != "schema_unmet"


async def test_evidence_and_logs_never_contain_response_or_prompt_text() -> None:
    harness = Harness(replying(RESPONSE_SENTINEL))
    session_id = await harness.new_session(outputFormat=FORMAT)

    result = await prompt(harness, session_id, PROMPT_SENTINEL)

    evidence = result["failure"]["evidence"]
    assert RESPONSE_SENTINEL not in evidence
    assert PROMPT_SENTINEL not in evidence
    assert PROMPT_SENTINEL not in str(harness.writer.messages)
