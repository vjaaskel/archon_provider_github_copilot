# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import json
from typing import Any

from archon_copilot.dispatch import Dispatcher
from archon_copilot.framing import Message, Oversized
from archon_copilot.logging import LogEvent, LogLevel
from fakes import FakeFactory


class RecordingLog:
    def __init__(self) -> None:
        self.entries: list[tuple[LogLevel, LogEvent]] = []

    async def emit(self, level: LogLevel, event: LogEvent) -> None:
        self.entries.append((level, event))


async def handle(frame: Message | Oversized) -> dict[str, Any] | None:
    response = await Dispatcher(RecordingLog(), FakeFactory()).handle(frame)
    if response is None:
        return None
    decoded: dict[str, Any] = json.loads(response)
    return decoded


def line(obj: object) -> Message:
    return Message(json.dumps(obj).encode())


async def test_unknown_method_request_is_method_not_found() -> None:
    response = await handle(
        line({"jsonrpc": "2.0", "id": 5, "method": "nope", "params": {}})
    )

    assert response is not None
    assert response["id"] == 5
    assert response["error"]["code"] == -32601


async def test_unknown_param_fields_are_invalid_params() -> None:
    response = await handle(
        line(
            {
                "jsonrpc": "2.0",
                "id": "abc",
                "method": "initialize",
                "params": {"protocolVersion": 1, "extra": True},
            }
        )
    )

    assert response is not None
    assert response["id"] == "abc"
    assert response["error"]["code"] == -32602


async def test_unknown_notification_produces_no_output() -> None:
    assert await handle(line({"jsonrpc": "2.0", "method": "whatever"})) is None


async def test_invalid_json_is_parse_error_with_null_id() -> None:
    response = await handle(Message(b"{not json"))

    assert response is not None
    assert response["id"] is None
    assert response["error"]["code"] == -32700


async def test_invalid_utf8_is_parse_error() -> None:
    response = await handle(Message(b'{"a":"\xff"}'))

    assert response is not None
    assert response["error"]["code"] == -32700


async def test_bad_envelope_is_invalid_request() -> None:
    for bad in ([1, 2], {"jsonrpc": "1.0", "id": 1, "method": "x"}, {"id": 1}):
        response = await handle(line(bad))
        assert response is not None
        assert response["id"] is None
        assert response["error"]["code"] == -32600


async def test_oversized_frame_is_invalid_request_with_null_id() -> None:
    response = await handle(Oversized())

    assert response is not None
    assert response["id"] is None
    assert response["error"]["code"] == -32600


async def test_error_messages_do_not_echo_input() -> None:
    secret = "SENTINEL-PROMPT-TEXT"
    response = await handle(
        line(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": 1, "prompt": secret},
            }
        )
    )

    assert secret not in json.dumps(response)
