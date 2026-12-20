# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

import pytest

from archon_copilot.events import map_event
from fakes import (
    FakeEvent,
    delta,
    event,
    idle,
    thought,
    tool_complete,
    tool_output,
    tool_progress,
    tool_start,
)
from schema_helpers import load_schema


def mapped(item: FakeEvent) -> list[dict[str, Any]]:
    return [
        chunk.model_dump(mode="json", by_alias=True, exclude_none=True)
        for chunk in map_event(item)
    ]


def test_message_delta_is_agent_message_chunk() -> None:
    assert mapped(delta("hel")) == [{"type": "agent_message_chunk", "text": "hel"}]


def test_reasoning_delta_is_agent_thought_chunk() -> None:
    assert mapped(thought("hmm")) == [{"type": "agent_thought_chunk", "text": "hmm"}]


def test_tool_start_is_tool_call() -> None:
    assert mapped(tool_start("t1", "bash")) == [
        {"type": "tool_call", "toolCallId": "t1", "name": "bash"}
    ]


@pytest.mark.parametrize("make", [tool_progress, tool_output])
def test_tool_output_is_heartbeat(make: Any) -> None:  # noqa: ANN401
    assert mapped(make("t1")) == [{"type": "heartbeat"}]


def test_tool_complete_is_terminal_update() -> None:
    assert mapped(tool_complete("t1", content="done")) == [
        {
            "type": "tool_call_update",
            "toolCallId": "t1",
            "status": "completed",
            "output": "done",
        }
    ]
    assert mapped(tool_complete("t1", success=False))[0]["status"] == "failed"


def test_long_tool_output_is_truncated_and_flagged() -> None:
    chunk = mapped(tool_complete("t1", content="x" * 20000))[0]

    assert len(chunk["output"]) == 16384
    assert chunk["outputTruncated"] is True


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        ("subagent.started", "started"),
        ("subagent.completed", "completed"),
        ("subagent.failed", "failed"),
    ],
)
def test_subagent_events_are_subtasks(kind: str, status: str) -> None:
    chunks = mapped(
        event(kind, tool_call_id="s1", agent_name="explore", agent_description="d")
    )

    assert chunks == [
        {
            "type": "subtask",
            "taskId": "s1",
            "status": status,
            "description": "d",
            "taskType": "explore",
        }
    ]


def test_compaction_events() -> None:
    assert mapped(event("session.compaction_start")) == [
        {"type": "compaction", "phase": "started"}
    ]
    assert mapped(event("session.compaction_complete", success=True)) == [
        {"type": "compaction", "phase": "completed"}
    ]


def test_warning_event() -> None:
    chunks = mapped(event("session.warning", warning_type="slow", message="careful"))

    assert chunks == [{"type": "warning", "code": "slow", "message": "careful"}]


@pytest.mark.parametrize(
    "item", [idle(), event("session.error", message="x"), event("brand.new_kind")]
)
def test_other_kinds_map_to_no_chunks(item: FakeEvent) -> None:
    assert mapped(item) == []


def test_mapped_chunks_validate_against_the_pinned_schema() -> None:
    validator = load_schema("ProviderChunk")

    for item in (delta("a"), tool_start("t"), tool_complete("t"), tool_progress("t")):
        for chunk in mapped(item):
            validator.validate(chunk)
