# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

from archon_copilot.contract_models import (
    ProviderCheckCredentialRequest,
    ProviderListModelsRequest,
)
from archon_copilot.credentials import check_credential
from archon_copilot.models import list_models
from fakes import FakeFactory


async def check(factory: FakeFactory, request: dict[str, Any]) -> None:
    await check_credential(
        ProviderCheckCredentialRequest.model_validate(request), factory
    )


async def run_list(factory: FakeFactory, request: dict[str, Any]) -> None:
    await list_models(ProviderListModelsRequest.model_validate(request), factory)


async def test_check_credential_cli_path_reaches_factory() -> None:
    factory = FakeFactory()

    await check(factory, {"assistantConfig": {"cliPath": "C:/tools/copilot.exe"}})

    assert factory.calls[0]["connection"].path == "C:/tools/copilot.exe"


async def test_list_models_cli_path_reaches_factory() -> None:
    factory = FakeFactory()

    await run_list(
        factory,
        {"scope": "user", "assistantConfig": {"cliPath": "C:/tools/copilot.exe"}},
    )

    assert factory.calls[0]["connection"].path == "C:/tools/copilot.exe"


async def test_check_credential_without_cli_path_uses_default_connection() -> None:
    factory = FakeFactory()

    await check(factory, {})

    assert "connection" not in factory.calls[0]


async def test_check_credential_request_env_passed_as_runtime_env() -> None:
    factory = FakeFactory()

    await check(factory, {"env": {"GH_TOKEN": "x"}})

    assert factory.calls[0]["env"] == {"GH_TOKEN": "x"}


async def test_check_credential_missing_cli_is_check_failed() -> None:
    factory = FakeFactory(create_error=OSError("missing"))

    response = await check_credential(
        ProviderCheckCredentialRequest.model_validate(
            {"assistantConfig": {"cliPath": "nope"}}
        ),
        factory,
    )

    assert response.root.state == "check_failed"


async def test_list_models_missing_cli_is_failed() -> None:
    factory = FakeFactory(create_error=OSError("missing"))

    response = await list_models(
        ProviderListModelsRequest.model_validate(
            {"scope": "user", "assistantConfig": {"cliPath": "nope"}}
        ),
        factory,
    )

    assert response.root.state == "failed"
