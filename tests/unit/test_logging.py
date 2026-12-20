# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import json
from typing import Any

from archon_copilot.logging import LogEmitter, LogEvent, LogLevel
from schema_helpers import load_schema, schema_defs


class CollectingWriter:
    def __init__(self) -> None:
        self.messages: list[bytes] = []

    async def write(self, message: bytes) -> None:
        self.messages.append(message)


async def test_log_notification_matches_schema() -> None:
    writer = CollectingWriter()

    await LogEmitter(writer).emit(LogLevel.WARN, LogEvent.UNKNOWN_METHOD)

    notification = json.loads(writer.messages[0])
    assert notification["jsonrpc"] == "2.0"
    assert notification["method"] == "_archon/log"
    assert "id" not in notification
    load_schema("ProviderLogNotification").validate(notification["params"])


async def test_denial_entry_carries_tool_reason_and_optional_pattern() -> None:
    writer = CollectingWriter()
    emitter = LogEmitter(writer)

    await emitter.emit_denial("view", "protected_path", "a/**")
    await emitter.emit_denial("bash", "unevaluable", None)

    first, second = (json.loads(m) for m in writer.messages)
    for note in (first, second):
        assert note["method"] == "_archon/log"
        load_schema("ProviderLogNotification").validate(note["params"])
        assert note["params"]["level"] == "warn"
        assert note["params"]["msg"] == "Denied a tool call"
    assert first["params"]["bindings"] == {
        "event": LogEvent.TOOL_DENIED.value,
        "tool": "view",
        "reason": "protected_path",
        "pattern": "a/**",
    }
    assert "pattern" not in second["params"]["bindings"]


async def test_levels_come_from_the_schema_enum() -> None:
    definition: Any = schema_defs()["ProviderLogNotification"]
    allowed = set(definition["properties"]["level"]["enum"])

    assert {level.value for level in LogLevel} <= allowed


async def test_messages_are_static_and_bindings_are_enum_valued() -> None:
    writer = CollectingWriter()
    emitter = LogEmitter(writer)

    for event in LogEvent:
        await emitter.emit(LogLevel.INFO, event)

    event_values = {event.value for event in LogEvent}
    messages = [json.loads(m)["params"] for m in writer.messages]
    assert len({p["msg"] for p in messages}) == len(LogEvent)
    for params in messages:
        assert set(params["bindings"]) == {"event"}
        assert params["bindings"]["event"] in event_values
