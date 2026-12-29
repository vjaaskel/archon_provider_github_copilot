# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

from archon_copilot.descriptor import build_descriptor
from conftest import SpawnProvider
from schema_helpers import load_schema


def initialize_request(request_id: int = 1, **overrides: object) -> dict[str, Any]:
    params: dict[str, Any] = {
        "protocolVersion": 1,
        "clientCapabilities": {
            "fs": {"readTextFile": False, "writeTextFile": False},
            "terminal": False,
            "_meta": {"archon": {"protocol": 8}},
        },
    }
    params.update(overrides)
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "initialize",
        "params": params,
    }


def test_initialize_returns_descriptor(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()

    provider.send(initialize_request(7))
    response = provider.read_message()

    assert response["id"] == 7
    result = response["result"]
    load_schema("ProviderInitializeResponse").validate(result)
    assert result["protocolVersion"] == 1
    assert result["agentCapabilities"]["_meta"]["archon"] == build_descriptor()
    assert result["agentCapabilities"]["_meta"]["archon"]["id"] == "github-copilot"
    capabilities = result["agentCapabilities"]["_meta"]["archon"]["capabilities"]
    assert capabilities["sessionResume"] is True
    assert capabilities["sessionFork"] is True


def test_initialize_is_idempotent_and_answers_with_own_version(
    spawn_provider: SpawnProvider,
) -> None:
    provider = spawn_provider()

    provider.send(initialize_request(1))
    first = provider.read_message()
    provider.send(initialize_request(2))
    second = provider.read_message()
    provider.send(initialize_request(3, protocolVersion=2))
    third = provider.read_message()

    assert second["result"] == first["result"]
    assert third["id"] == 3
    assert third["result"] == first["result"]
    assert third["result"]["protocolVersion"] == 1
