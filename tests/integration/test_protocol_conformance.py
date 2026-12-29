# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import json
from typing import Any

from archon_copilot.framing import Message
from fakes import FakeSession, Harness, idle, prompt_params
from test_initialize import initialize_request

METHOD_NOT_FOUND = -32601


async def test_every_launch_method_is_implemented() -> None:
    harness = Harness(FakeSession(script=[idle()]))

    initialized = await harness.dispatcher.handle(
        Message(json.dumps(initialize_request(1)).encode())
    )
    assert initialized is not None
    assert "result" in json.loads(initialized)

    calls: list[tuple[str, Any]] = [
        ("_archon/diagnose", {}),
        ("_archon/check_credential", {}),
        ("_archon/list_models", {"scope": "user"}),
        (
            "_archon/resolve_credential_model",
            {"model": "claude-sonnet-5.5", "cwd": "/work"},
        ),
    ]
    for method, params in calls:
        response = await harness.call(method, params)
        assert "result" in response, method

    session_id = await harness.new_session()
    prompt = await harness.call("session/prompt", prompt_params(session_id))
    assert "result" in prompt


async def test_resolve_credential_model_passes_the_model_through() -> None:
    harness = Harness()

    response = await harness.call(
        "_archon/resolve_credential_model",
        {"model": "claude-sonnet-5.5", "cwd": "/work"},
    )
    empty = await harness.call("_archon/resolve_credential_model", {"cwd": "/work"})
    invalid = await harness.call("_archon/resolve_credential_model", {})

    assert response["result"] == {"model": "claude-sonnet-5.5"}
    assert empty["result"] == {}
    assert invalid["error"]["code"] == -32602


async def test_unknown_method_error_names_the_method() -> None:
    response = await Harness().call("_archon/nope", {})

    assert response["error"]["code"] == METHOD_NOT_FOUND
    assert "_archon/nope" in response["error"]["message"]
