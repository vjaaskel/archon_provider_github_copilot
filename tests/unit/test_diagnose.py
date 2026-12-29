# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from pathlib import Path

import pytest

from archon_copilot.contract_models import ProviderDiagnoseRequest, Status4
from archon_copilot.diagnose import diagnose
from fakes import FakeClient, FakeFactory, FakeModel, FakePolicy

SECRET = "ghp_SECRET_TOKEN_VALUE"


def _request(cli_path: str | None = None) -> ProviderDiagnoseRequest:
    config = {"cliPath": cli_path} if cli_path else None
    return ProviderDiagnoseRequest.model_validate({"assistantConfig": config})


@pytest.fixture
def cli_file(tmp_path: Path) -> str:
    path = tmp_path / "copilot"
    path.write_text("")
    return str(path)


@pytest.fixture(autouse=True)
def _no_env_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COPILOT_CLI_PATH", raising=False)


async def test_cli_missing_fails_and_skips_rest() -> None:
    response = await diagnose(_request(), FakeFactory(), which=lambda _: None)

    cli, auth, models = response.checks
    assert (cli.id, cli.status) == ("cli", Status4.fail)
    assert cli.remedy is not None
    assert "cliPath" in cli.remedy
    assert "COPILOT_CLI_PATH" in cli.remedy
    assert "Install" in cli.remedy
    assert (auth.status, models.status) == (Status4.skip, Status4.skip)


async def test_invalid_configured_path_has_distinct_message() -> None:
    missing = await diagnose(_request(), FakeFactory(), which=lambda _: None)
    invalid = await diagnose(
        _request("/no/such/copilot"), FakeFactory(), which=lambda _: "/usr/bin/copilot"
    )

    assert invalid.checks[0].status is Status4.fail
    assert invalid.checks[0].message != missing.checks[0].message
    assert invalid.checks[0].remedy != missing.checks[0].remedy


async def test_not_authenticated_fails_auth_and_skips_models(cli_file: str) -> None:
    factory = FakeFactory(FakeClient(is_authenticated=False))

    response = await diagnose(_request(cli_file), factory)

    assert [c.status for c in response.checks] == [
        Status4.ok,
        Status4.fail,
        Status4.skip,
    ]
    assert response.checks[1].remedy


async def test_zero_models_fails_never_ok(cli_file: str) -> None:
    factory = FakeFactory(FakeClient(models=[FakeModel(policy=FakePolicy("disabled"))]))

    response = await diagnose(_request(cli_file), factory)

    assert response.checks[2].status is Status4.fail
    assert response.checks[2].remedy


async def test_healthy_reports_three_ok_with_model_count(cli_file: str) -> None:
    factory = FakeFactory(FakeClient(models=[FakeModel("a"), FakeModel("b")]))

    response = await diagnose(_request(cli_file), factory)

    assert [c.id for c in response.checks] == ["cli", "auth", "models"]
    assert all(c.status is Status4.ok for c in response.checks)
    assert "2" in response.checks[2].message


async def test_path_lookup_is_used_when_nothing_configured() -> None:
    response = await diagnose(
        _request(), FakeFactory(), which=lambda _: "/usr/bin/copilot"
    )

    assert response.checks[0].status is Status4.ok


async def test_config_beats_env(monkeypatch: pytest.MonkeyPatch, cli_file: str) -> None:
    monkeypatch.setenv("COPILOT_CLI_PATH", cli_file)

    response = await diagnose(_request("/no/such/copilot"), FakeFactory())

    assert response.checks[0].status is Status4.fail


async def test_env_beats_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COPILOT_CLI_PATH", "/no/such/copilot")

    response = await diagnose(
        _request(), FakeFactory(), which=lambda _: "/usr/bin/copilot"
    )

    assert response.checks[0].status is Status4.fail


@pytest.mark.parametrize("stage", ["start", "auth", "models"])
async def test_runtime_errors_never_leak_text(cli_file: str, stage: str) -> None:
    error = RuntimeError(f"token {SECRET} prompt text")
    client = FakeClient(
        start_error=error if stage == "start" else None,
        auth_error=error if stage == "auth" else None,
        models_error=error if stage == "models" else None,
    )

    response = await diagnose(_request(cli_file), FakeFactory(client))

    dumped = response.model_dump_json()
    assert SECRET not in dumped
    assert "prompt text" not in dumped
    assert all(c.remedy for c in response.checks if c.status is Status4.fail)
    assert any(c.status is Status4.fail for c in response.checks)
