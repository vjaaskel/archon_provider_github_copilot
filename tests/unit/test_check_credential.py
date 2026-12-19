# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

import pytest
from copilot._jsonrpc import JsonRpcError, ProcessExitedError
from pytest_mock import MockerFixture

from archon_copilot.contract_models import ProviderCheckCredentialRequest
from archon_copilot.credentials import check_credential
from fakes import FakeClient, FakeFactory, FakeModel, FakePolicy


async def check(
    factory: FakeFactory, request: dict[str, Any] | None = None
) -> dict[str, Any]:
    response = await check_credential(
        ProviderCheckCredentialRequest.model_validate(request or {}), factory
    )
    result: dict[str, Any] = response.model_dump(mode="json", exclude_none=True)
    return result


async def test_check_credential_unauthenticated_is_not_connected() -> None:
    result = await check(FakeFactory(FakeClient(is_authenticated=False)))

    assert result == {"state": "not_connected", "source": "native"}


async def test_check_credential_with_enabled_model_is_usable() -> None:
    result = await check(FakeFactory())

    assert result == {"state": "usable", "source": "native"}


async def test_check_credential_empty_model_list_is_unusable() -> None:
    result = await check(FakeFactory(FakeClient(models=[])))

    assert result["state"] == "unusable"
    assert result["evidence"]


async def test_check_credential_all_models_disabled_is_unusable() -> None:
    models = [FakeModel(policy=FakePolicy("disabled"))]

    result = await check(FakeFactory(FakeClient(models=models)))

    assert result["state"] == "unusable"
    assert result["evidence"]


async def test_check_credential_forbidden_code_is_unusable(
    mocker: MockerFixture,
) -> None:
    mocker.patch("archon_copilot.credentials.AUTH_FORBIDDEN_CODES", frozenset({-32003}))
    client = FakeClient(models_error=JsonRpcError(-32003, "no seat"))

    result = await check(FakeFactory(client))

    assert result["state"] == "unusable"
    assert result["evidence"]


async def test_check_credential_rejected_host_credential_is_not_refreshed(
    mocker: MockerFixture,
) -> None:
    mocker.patch("archon_copilot.credentials.AUTH_FORBIDDEN_CODES", frozenset({-32003}))
    client = FakeClient(auth_error=JsonRpcError(-32003, "bad credentials"))
    factory = FakeFactory(client)

    result = await check(factory)

    assert result["state"] == "unusable"
    assert len(factory.calls) == 1


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError(),
        OSError("no network"),
        ProcessExitedError("exited"),
        RuntimeError("boom"),
        ValueError("unknown"),
        JsonRpcError(-32000, "other"),
        JsonRpcError(-32601, "missing"),
    ],
)
async def test_check_credential_transient_errors_are_check_failed(
    error: Exception,
) -> None:
    result = await check(FakeFactory(FakeClient(auth_error=error)))

    assert result["state"] == "check_failed"
    assert result["evidence"]
    assert result["source"] == "native"


async def test_check_credential_start_failure_is_check_failed() -> None:
    result = await check(FakeFactory(FakeClient(start_error=OSError("no cli"))))

    assert result["state"] == "check_failed"


async def test_check_credential_client_stopped_after_every_outcome() -> None:
    client = FakeClient(models_error=RuntimeError("x"))

    await check(FakeFactory(client))

    assert client.stop_calls == 1


async def test_check_credential_hanging_start_times_out_and_stops(
    mocker: MockerFixture,
) -> None:
    mocker.patch("archon_copilot.credentials.DEFAULT_TIMEOUT_SECONDS", 0.05)
    client = FakeClient(hang_on_start=True)

    result = await check(FakeFactory(client))

    assert result["state"] == "check_failed"
    assert client.stop_calls == 1
