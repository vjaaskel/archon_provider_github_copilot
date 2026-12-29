# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.
import pytest

from archon_copilot.credentials import (
    CliPathSource,
    read_cli_path,
    resolve_cli_path,
)

ENV = {"COPILOT_CLI_PATH": "/env/copilot"}


def found(_name: str) -> str:
    return "/path/copilot"


def missing(_name: str) -> None:
    return None


def test_config_beats_env_and_path() -> None:
    resolved = resolve_cli_path({"cliPath": "/cfg/copilot"}, env=ENV, which=found)

    assert resolved is not None
    assert (resolved.path, resolved.source) == ("/cfg/copilot", CliPathSource.CONFIG)


def test_env_beats_path() -> None:
    resolved = resolve_cli_path(None, env=ENV, which=found)

    assert resolved is not None
    assert (resolved.path, resolved.source) == ("/env/copilot", CliPathSource.ENV)


def test_empty_config_and_env_are_ignored() -> None:
    resolved = resolve_cli_path(
        {"cliPath": ""}, env={"COPILOT_CLI_PATH": ""}, which=found
    )

    assert resolved is not None
    assert (resolved.path, resolved.source) == ("/path/copilot", CliPathSource.PATH)


def test_nothing_found_returns_none() -> None:
    assert resolve_cli_path({}, env={}, which=missing) is None


def test_read_cli_path_uses_env_but_not_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COPILOT_CLI_PATH", "/env/copilot")
    assert read_cli_path(None) == "/env/copilot"

    monkeypatch.delenv("COPILOT_CLI_PATH")
    assert read_cli_path(None) is None
