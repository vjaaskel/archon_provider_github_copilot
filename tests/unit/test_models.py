# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

import pytest
from copilot._jsonrpc import JsonRpcError

from archon_copilot.contract_models import ProviderListModelsRequest
from archon_copilot.models import list_models
from fakes import FakeClient, FakeFactory, FakeModel, FakePolicy


async def run(
    factory: FakeFactory, request: dict[str, Any] | None = None
) -> dict[str, Any]:
    response = await list_models(
        ProviderListModelsRequest.model_validate(request or {"scope": "user"}),
        factory,
    )
    result: dict[str, Any] = response.model_dump(mode="json", exclude_none=True)
    return result


async def test_list_models_maps_id_name_and_reasoning_levels() -> None:
    models = [
        FakeModel("a", "Model A", supported_reasoning_efforts=["low", "high"]),
        FakeModel("b", "Model B"),
    ]

    result = await run(FakeFactory(FakeClient(models=models)))

    assert result == {
        "state": "models",
        "models": [
            {"id": "a", "label": "Model A", "reasoningLevels": ["low", "high"]},
            {"id": "b", "label": "Model B"},
        ],
    }


async def test_list_models_excludes_disabled_policy_models() -> None:
    models = [FakeModel("on"), FakeModel("off", policy=FakePolicy("disabled"))]

    result = await run(FakeFactory(FakeClient(models=models)))

    assert [model["id"] for model in result["models"]] == ["on"]


async def test_list_models_empty_list_is_models_state() -> None:
    result = await run(FakeFactory(FakeClient(models=[])))

    assert result == {"state": "models", "models": []}


async def test_list_models_unauthenticated_is_not_connected() -> None:
    result = await run(FakeFactory(FakeClient(is_authenticated=False)))

    assert result == {"state": "not_connected"}


async def test_list_models_method_not_found_is_unsupported() -> None:
    client = FakeClient(models_error=JsonRpcError(-32601, "missing"))

    result = await run(FakeFactory(client))

    assert result == {"state": "unsupported"}


@pytest.mark.parametrize("error", [TimeoutError(), OSError("x"), RuntimeError("x")])
async def test_list_models_transient_error_is_failed_with_reason(
    error: Exception,
) -> None:
    result = await run(FakeFactory(FakeClient(models_error=error)))

    assert result["state"] == "failed"
    assert result["reason"]


async def test_list_models_host_token_reaches_client_as_github_token() -> None:
    factory = FakeFactory()
    credential = {"vendor": "github-copilot", "kind": "api_key", "key": "tok"}

    await run(factory, {"scope": "user", "userCredentials": [credential]})

    assert factory.calls[0]["github_token"] == "tok"
    assert "env" not in factory.calls[0]


async def test_list_models_without_token_uses_logged_in_user() -> None:
    factory = FakeFactory()

    await run(factory)

    assert factory.calls[0] == {"use_logged_in_user": True}
