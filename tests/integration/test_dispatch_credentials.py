# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio
import json
from typing import Any

import pytest

from archon_copilot.dispatch import Dispatcher
from archon_copilot.framing import Message
from archon_copilot.logging import LogEvent, LogLevel
from fakes import FakeClient, FakeFactory


class RecordingLog:
    async def emit(self, level: LogLevel, event: LogEvent) -> None:  # noqa: ARG002
        return None


async def request(
    factory: FakeFactory,
    method: str,
    params: object,
    request_id: int = 1,
) -> dict[str, Any]:
    frame = Message(
        json.dumps(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        ).encode()
    )
    response = await Dispatcher(RecordingLog(), factory).handle(frame)
    assert response is not None
    decoded: dict[str, Any] = json.loads(response)
    return decoded


async def test_check_credential_valid_params_return_result() -> None:
    response = await request(FakeFactory(), "_archon/check_credential", {})

    assert response["id"] == 1
    assert response["result"] == {"state": "usable", "source": "native"}


@pytest.mark.parametrize("params", [{"bogus": 1}, [1], "x", None])
async def test_check_credential_invalid_params_return_32602(params: Any) -> None:  # noqa: ANN401
    response = await request(FakeFactory(), "_archon/check_credential", params)

    assert response["error"]["code"] == -32602


async def test_check_credential_reflects_current_state_on_repeat() -> None:
    client = FakeClient()
    factory = FakeFactory(client)

    first = await request(factory, "_archon/check_credential", {})
    client.is_authenticated = False
    second = await request(factory, "_archon/check_credential", {})

    assert first["result"]["state"] == "usable"
    assert second["result"]["state"] == "not_connected"


async def test_check_credential_concurrent_requests_get_own_responses() -> None:
    factory = FakeFactory()

    first, second = await asyncio.gather(
        request(factory, "_archon/check_credential", {}, 1),
        request(factory, "_archon/check_credential", {}, 2),
    )

    assert (first["id"], second["id"]) == (1, 2)
    assert first["result"] == second["result"]


async def test_list_models_returns_runtime_enabled_list() -> None:
    response = await request(FakeFactory(), "_archon/list_models", {"scope": "user"})

    assert response["result"] == {
        "state": "models",
        "models": [{"id": "gpt-test", "label": "GPT Test"}],
    }


@pytest.mark.parametrize("params", [{}, {"scope": "bad"}, {"scope": "user", "x": 1}])
async def test_list_models_invalid_params_return_32602(params: dict[str, Any]) -> None:
    response = await request(FakeFactory(), "_archon/list_models", params)

    assert response["error"]["code"] == -32602
