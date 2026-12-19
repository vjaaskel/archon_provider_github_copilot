# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from archon_copilot.framing import MAX_MESSAGE_BYTES
from conftest import SpawnProvider
from test_initialize import initialize_request


def test_unknown_method_returns_32601(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()

    provider.send({"jsonrpc": "2.0", "id": 3, "method": "session/new", "params": {}})
    response = provider.read_message()

    assert response["id"] == 3
    assert response["error"]["code"] == -32601


def test_request_before_initialize_returns_32601(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()

    provider.send({"jsonrpc": "2.0", "id": 1, "method": "session/prompt"})

    assert provider.read_message()["error"]["code"] == -32601


def test_unknown_params_return_32602(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()
    request = initialize_request(4)
    request["params"]["unexpected"] = 1

    provider.send(request)
    response = provider.read_message()

    assert response["id"] == 4
    assert response["error"]["code"] == -32602


def test_invalid_json_returns_32700(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()

    provider.send_raw(b"{broken\n")
    response = provider.read_message()

    assert response["id"] is None
    assert response["error"]["code"] == -32700


def test_bad_envelope_returns_32600(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()

    provider.send_raw(b'{"jsonrpc":"2.0","id":1}\n')

    assert provider.read_message()["error"]["code"] == -32600


def test_oversized_line_returns_32600_and_provider_recovers(
    spawn_provider: SpawnProvider,
) -> None:
    provider = spawn_provider()

    provider.send_raw(b"a" * (MAX_MESSAGE_BYTES + 1) + b"\n")
    error = provider.read_message()
    provider.send(initialize_request(9))
    response = provider.read_message()

    assert error["id"] is None
    assert error["error"]["code"] == -32600
    assert response["id"] == 9
    assert "result" in response


def test_unknown_notification_and_blank_lines_produce_no_output(
    spawn_provider: SpawnProvider,
) -> None:
    provider = spawn_provider()

    provider.send_raw(b"\n\n")
    provider.send({"jsonrpc": "2.0", "method": "unknown/notify"})
    provider.close_stdin()

    assert provider.read_all_stdout() == []
