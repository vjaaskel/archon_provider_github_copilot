# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from pathlib import Path

import pytest

from archon_copilot.contract_models import ProviderDiagnoseResponse
from fakes import FakeClient, Harness


async def test_diagnose_returns_valid_response(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cli = tmp_path / "copilot"
    cli.write_text("")
    monkeypatch.setenv("COPILOT_CLI_PATH", str(cli))
    harness = Harness(client=FakeClient())

    response = await harness.call("_archon/diagnose", {})

    result = ProviderDiagnoseResponse.model_validate(response["result"])
    assert [c.status.value for c in result.checks] == ["ok", "ok", "ok"]
    assert harness.writer.messages == []


async def test_diagnose_rejects_undeclared_params() -> None:
    response = await Harness().call("_archon/diagnose", {"bogus": 1})

    assert response["error"]["code"] == -32602
