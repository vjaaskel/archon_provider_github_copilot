# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""``_archon/log`` notifications with static messages and enum bindings."""

import json
from enum import StrEnum

from archon_copilot.contract_models import ProviderLogNotification
from archon_copilot.writer import MessageWriter


class LogLevel(StrEnum):
    """Levels allowed by the contract schema."""

    FATAL = "fatal"
    ERROR = "error"
    WARN = "warn"
    INFO = "info"
    DEBUG = "debug"
    TRACE = "trace"


class LogEvent(StrEnum):
    """Protocol events the plugin reports; the only binding values emitted."""

    PARSE_ERROR = "parse_error"
    INVALID_REQUEST = "invalid_request"
    OVERSIZED_FRAME = "oversized_frame"
    UNKNOWN_METHOD = "unknown_method"
    INVALID_PARAMS = "invalid_params"
    TOOL_DENIED = "tool_denied"
    FORK_STARTED = "fork_started"
    FORK_COMPLETED = "fork_completed"


_MESSAGES = {
    LogEvent.PARSE_ERROR: "Rejected a line that is not valid UTF-8 JSON",
    LogEvent.INVALID_REQUEST: "Rejected a message with an invalid JSON-RPC envelope",
    LogEvent.OVERSIZED_FRAME: "Rejected a line over the maximum message size",
    LogEvent.UNKNOWN_METHOD: "Rejected a request for an unsupported method",
    LogEvent.INVALID_PARAMS: "Rejected a request with invalid params",
    LogEvent.TOOL_DENIED: "Denied a tool call",
    LogEvent.FORK_STARTED: "Forking a session",
    LogEvent.FORK_COMPLETED: "Forked a session",
}


class LogEmitter:
    """Write ``_archon/log`` notifications through the single writer."""

    def __init__(self, writer: MessageWriter) -> None:
        self._writer = writer

    async def emit(self, level: LogLevel, event: LogEvent) -> None:
        """Emit one log entry; no caller-supplied text is ever included."""
        await self._send(level, event, {})

    async def emit_denial(self, tool: str, reason: str, pattern: str | None) -> None:
        """Emit a denial entry; ``pattern`` is the operator-configured glob."""
        bindings = {"tool": tool, "reason": reason}
        if pattern is not None:
            bindings["pattern"] = pattern
        await self._send(LogLevel.WARN, LogEvent.TOOL_DENIED, bindings)

    async def _send(
        self, level: LogLevel, event: LogEvent, extra: dict[str, str]
    ) -> None:
        params = ProviderLogNotification.model_validate(
            {
                "level": level.value,
                "msg": _MESSAGES[event],
                "bindings": {"event": event.value, **extra},
            }
        )
        message = {
            "jsonrpc": "2.0",
            "method": "_archon/log",
            "params": params.model_dump(mode="json", by_alias=True),
        }
        await self._writer.write(json.dumps(message).encode("utf-8"))
