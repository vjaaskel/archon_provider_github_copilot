# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Per-turn state: text, tool-call bookkeeping and the result."""

import asyncio
from dataclasses import dataclass, field
from typing import Any

from archon_copilot.contract_models import (
    ProviderChunk1,
    ProviderEvent,
    ProviderStopReason,
)
from archon_copilot.events import (
    TOOL_OUTPUT_KINDS,
    Kind,
    event_kind,
    map_event,
    tool_call_id,
    tool_closed,
)

# Shell output newer than this means the turn still has observed work.
ACTIVITY_WINDOW_SECONDS = 5.0


@dataclass
class ToolCall:
    """One opened tool invocation."""

    tool_call_id: str
    name: str
    last_output_at: float | None = None


@dataclass
class Turn:
    """State of one prompt-to-result exchange."""

    session_id: str
    text_parts: list[str] = field(default_factory=list)
    open_tools: dict[str, ToolCall] = field(default_factory=dict)
    closed_tools: dict[str, ToolCall] = field(default_factory=dict)
    errored: bool = False
    cancelled: bool = False
    done: bool = False
    inbox: asyncio.Queue[Any] = field(default_factory=asyncio.Queue)
    finished: asyncio.Event = field(default_factory=asyncio.Event)

    def process(self, event: Any, now: float) -> list[ProviderEvent]:  # noqa: ANN401
        """Apply one SDK event and return the chunks to send, in order."""
        kind = event_kind(event)
        call_id = tool_call_id(event)
        if kind is Kind.ERROR:
            self.errored = True
            return []
        if kind is Kind.MESSAGE_DELTA:
            self.text_parts.append(getattr(event.data, "delta_content", "") or "")
        elif kind is Kind.TOOL_START:
            if call_id is None or call_id in self.open_tools | self.closed_tools:
                return []
            name = str(getattr(event.data, "tool_name", "") or "tool")
            self.open_tools[call_id] = ToolCall(call_id, name)
        elif kind in TOOL_OUTPUT_KINDS:
            tool = self.open_tools.get(call_id or "")
            if tool is None:
                return []
            tool.last_output_at = now
        elif kind is Kind.TOOL_COMPLETE:
            tool = self.open_tools.pop(call_id or "", None)
            if tool is None:
                return []
            self.closed_tools[tool.tool_call_id] = tool
        return map_event(event)

    def close_open_tools(self, status: str) -> list[ProviderEvent]:
        """Close every tool call still open, once, with ``status``."""
        chunks = [tool_closed(call_id, status) for call_id in self.open_tools]
        self.closed_tools.update(self.open_tools)
        self.open_tools.clear()
        return chunks

    def has_observed_work(self, now: float) -> bool:
        """Return whether any tool call showed output within the activity window."""
        return any(
            tool.last_output_at is not None
            and now - tool.last_output_at < ACTIVITY_WINDOW_SECONDS
            for tool in (*self.open_tools.values(), *self.closed_tools.values())
        )

    def should_settle(self, now: float) -> bool:
        """Return whether ``settled`` may follow the result."""
        return not self.cancelled and not self.has_observed_work(now)

    @property
    def stop_reason(self) -> ProviderStopReason:
        """Return how the turn ended."""
        if self.cancelled:
            return ProviderStopReason.cancelled
        return ProviderStopReason.end_turn

    def build_result(self) -> ProviderChunk1:
        """Build the turn's single result; cost and tokens are never set."""
        payload: dict[str, Any] = {
            "type": "result",
            "sessionId": self.session_id,
            "text": "".join(self.text_parts),
            "stopReason": self.stop_reason.value,
        }
        if self.errored:
            payload["isError"] = True
        return ProviderChunk1.model_validate(payload)
