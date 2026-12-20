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
    ProviderFailure,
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
from archon_copilot.failures import classify_error
from archon_copilot.structured import ValidationOutcome, schema_unmet_failure
from archon_copilot.usage import UsageTotals

# Shell output newer than this means the turn still has observed work.
ACTIVITY_WINDOW_SECONDS = 5.0


@dataclass
class ToolCall:
    """One opened tool invocation."""

    tool_call_id: str
    name: str
    last_output_at: float | None = None


def not_found_result() -> ProviderChunk1:
    """Result for a resume id that matched no session; no model work happened."""
    return ProviderChunk1(
        type="result",
        text="",
        stopReason=ProviderStopReason.end_turn,
        tokensUnknown=True,
        sessionNotFound=True,
    )


@dataclass
class Turn:
    """State of one prompt-to-result exchange."""

    session_id: str
    resumed: bool = False
    text_parts: list[str] = field(default_factory=list)
    open_tools: dict[str, ToolCall] = field(default_factory=dict)
    closed_tools: dict[str, ToolCall] = field(default_factory=dict)
    usage: UsageTotals = field(default_factory=UsageTotals)
    failure: ProviderFailure | None = None
    usage_seen: bool = False
    cancelled: bool = False
    done: bool = False
    inbox: asyncio.Queue[Any] = field(default_factory=asyncio.Queue)
    finished: asyncio.Event = field(default_factory=asyncio.Event)

    def process(self, event: Any, now: float) -> list[ProviderEvent]:  # noqa: ANN401
        """Apply one SDK event and return the chunks to send, in order."""
        kind = event_kind(event)
        call_id = tool_call_id(event)
        if kind in (Kind.ERROR, Kind.USAGE):
            self._record(kind, event.data)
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

    def _record(self, kind: Kind, data: Any) -> None:  # noqa: ANN401
        if kind is Kind.USAGE:
            self.usage.add(data)
            self.usage_seen = True
        elif self.failure is None:
            self.failure = classify_error(data)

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
    def errored(self) -> bool:
        """Return whether the turn failed."""
        return self.failure is not None

    @property
    def stop_reason(self) -> ProviderStopReason:
        """Return how the turn ended."""
        if self.cancelled:
            return ProviderStopReason.cancelled
        return ProviderStopReason.end_turn

    def build_result(
        self, structured: ValidationOutcome | None = None
    ) -> ProviderChunk1:
        """Build the turn's single result; cost is never set."""
        payload: dict[str, Any] = {
            "type": "result",
            "sessionId": self.session_id,
            "text": "".join(self.text_parts),
            "stopReason": self.stop_reason.value,
        }
        if self.resumed:
            payload["resumed"] = True
        result = ProviderChunk1.model_validate(payload)
        if self.usage_seen:
            result.tokens = self.usage.to_token_usage()
        else:
            result.tokensUnknown = True
        if self.failure is not None:
            result.isError = True
            result.failure = self.failure
        elif structured is not None:
            if structured.ok:
                result.structuredOutput = structured.value
            else:
                result.isError = True
                result.failure = schema_unmet_failure(
                    structured.reason or "schema_violation"
                )
        return result
