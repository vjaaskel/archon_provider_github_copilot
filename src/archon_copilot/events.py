# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Pure mapping from Copilot SDK session events to Archon chunks."""

from enum import StrEnum
from typing import Any

from archon_copilot.contract_models import (
    ProviderChunk1,
    ProviderEvent,
    ProviderSettled,
)

MAX_TOOL_OUTPUT = 16384

Chunk = ProviderEvent | ProviderChunk1 | ProviderSettled


class Kind(StrEnum):
    """SDK event types this provider reacts to."""

    MESSAGE_DELTA = "assistant.message_delta"
    REASONING_DELTA = "assistant.reasoning_delta"
    TOOL_START = "tool.execution_start"
    TOOL_PROGRESS = "tool.execution_progress"
    TOOL_PARTIAL = "tool.execution_partial_result"
    TOOL_COMPLETE = "tool.execution_complete"
    SUBAGENT_STARTED = "subagent.started"
    SUBAGENT_COMPLETED = "subagent.completed"
    SUBAGENT_FAILED = "subagent.failed"
    COMPACTION_START = "session.compaction_start"
    COMPACTION_COMPLETE = "session.compaction_complete"
    WARNING = "session.warning"
    USAGE = "assistant.usage"
    ERROR = "session.error"
    IDLE = "session.idle"


TOOL_OUTPUT_KINDS = frozenset({Kind.TOOL_PROGRESS, Kind.TOOL_PARTIAL})


def event_kind(event: Any) -> Kind | None:  # noqa: ANN401
    """Return the handled kind of ``event``, or None for anything else."""
    raw = getattr(event.type, "value", event.type)
    try:
        return Kind(raw)
    except ValueError:
        return None


def tool_call_id(event: Any) -> str | None:  # noqa: ANN401
    """Return the tool call id carried by a tool event, if any."""
    value = getattr(event.data, "tool_call_id", None)
    return value if isinstance(value, str) and value else None


def _event(payload: dict[str, Any]) -> ProviderEvent:
    return ProviderEvent.model_validate(payload)


def _text(data: Any) -> str:  # noqa: ANN401
    value = getattr(data, "delta_content", None)
    return value if isinstance(value, str) else ""


def _tool_update(data: Any, call_id: str) -> ProviderEvent:  # noqa: ANN401
    failed = not getattr(data, "success", True)
    payload: dict[str, Any] = {
        "type": "tool_call_update",
        "toolCallId": call_id,
        "status": "failed" if failed else "completed",
    }
    content = getattr(getattr(data, "result", None), "content", None)
    if isinstance(content, str) and content:
        payload["output"] = content[:MAX_TOOL_OUTPUT]
        if len(content) > MAX_TOOL_OUTPUT:
            payload["outputTruncated"] = True
    return _event(payload)


def _subtask(data: Any, status: str) -> ProviderEvent | None:  # noqa: ANN401
    task_id = getattr(data, "tool_call_id", None)
    if not isinstance(task_id, str) or not task_id:
        return None
    payload: dict[str, Any] = {"type": "subtask", "taskId": task_id, "status": status}
    description = getattr(data, "agent_description", None)
    if isinstance(description, str):
        payload["description"] = description
    name = getattr(data, "agent_name", None)
    if isinstance(name, str):
        payload["taskType"] = name
    return _event(payload)


def tool_closed(call_id: str, status: str) -> ProviderEvent:
    """Build the terminal update the provider itself emits for an open tool call."""
    return _event({"type": "tool_call_update", "toolCallId": call_id, "status": status})


def map_event(event: Any) -> list[ProviderEvent]:  # noqa: ANN401, PLR0911
    """Map one SDK event to zero or more Archon chunks; unknown kinds map to none."""
    kind = event_kind(event)
    data = event.data
    call_id = tool_call_id(event)
    if kind is Kind.MESSAGE_DELTA:
        text = _text(data)
        return [_event({"type": "agent_message_chunk", "text": text})] if text else []
    if kind is Kind.REASONING_DELTA:
        text = _text(data)
        return [_event({"type": "agent_thought_chunk", "text": text})] if text else []
    if kind is Kind.TOOL_START and call_id:
        return [
            _event(
                {
                    "type": "tool_call",
                    "toolCallId": call_id,
                    "name": str(getattr(data, "tool_name", "") or "tool"),
                }
            )
        ]
    if kind in TOOL_OUTPUT_KINDS:
        return [_event({"type": "heartbeat"})]
    if kind is Kind.TOOL_COMPLETE and call_id:
        return [_tool_update(data, call_id)]
    subtask_status = {
        Kind.SUBAGENT_STARTED: "started",
        Kind.SUBAGENT_COMPLETED: "completed",
        Kind.SUBAGENT_FAILED: "failed",
    }
    if kind in subtask_status:
        subtask = _subtask(data, subtask_status[kind])
        return [subtask] if subtask else []
    if kind is Kind.COMPACTION_START:
        return [_event({"type": "compaction", "phase": "started"})]
    if kind is Kind.COMPACTION_COMPLETE:
        return [_event({"type": "compaction", "phase": "completed"})]
    if kind is Kind.WARNING:
        return [
            _event(
                {
                    "type": "warning",
                    "code": str(getattr(data, "warning_type", "") or "warning"),
                    "message": str(getattr(data, "message", "") or ""),
                }
            )
        ]
    return []
