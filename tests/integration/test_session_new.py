# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

import pytest

from fakes import FakeClient, Harness, new_session_params


async def test_session_new_returns_session_id_and_configures_copilot() -> None:
    harness = Harness()

    session_id = await harness.new_session(
        cwd="/work",
        model="gpt-test",
        nodeConfig={"reasoningEffort": "high"},
        env={"FOO": "bar"},
    )

    assert session_id == harness.client.session.session_id
    call = harness.client.create_calls[0]
    assert call["working_directory"] == "/work"
    assert call["model"] == "gpt-test"
    assert call["reasoning_effort"] == "high"
    assert call["streaming"] is True
    assert callable(call["on_permission_request"])
    assert harness.factory.calls[0]["env"] == {"FOO": "bar"}


async def test_system_prompt_is_appended_never_replaced() -> None:
    harness = Harness()

    await harness.new_session(
        systemPrompt=["base one", "base two"], appendSystemPrompt="extra"
    )

    assert harness.client.create_calls[0]["system_message"] == {
        "mode": "append",
        "content": "base one\n\nbase two\n\nextra",
    }


async def test_string_system_prompt_is_appended() -> None:
    harness = Harness()

    await harness.new_session(systemPrompt="only")

    assert harness.client.create_calls[0]["system_message"] == {
        "mode": "append",
        "content": "only",
    }


async def test_no_system_text_leaves_the_default_message() -> None:
    harness = Harness()

    await harness.new_session()

    assert harness.client.create_calls[0]["system_message"] is None


async def test_model_and_effort_fall_back_to_assistant_config() -> None:
    harness = Harness()

    await harness.new_session(
        assistantConfig={"model": "from-config", "reasoningEffort": "bogus"}
    )

    call = harness.client.create_calls[0]
    assert call["model"] == "from-config"
    assert call["reasoning_effort"] is None


@pytest.mark.parametrize("params", [{}, None, [1], {"cwd": ""}])
async def test_invalid_params_return_32602(params: Any) -> None:  # noqa: ANN401
    response = await Harness().call("session/new", params)

    assert response["error"]["code"] == -32602


async def test_failed_session_creation_is_an_internal_error() -> None:
    harness = Harness(client=FakeClient(create_error=RuntimeError("SECRET-DETAIL")))

    response = await harness.call("session/new", new_session_params())

    assert response["error"]["code"] == -32603
    assert "SECRET-DETAIL" not in str(response)
    assert harness.client.force_stop_calls == 1
