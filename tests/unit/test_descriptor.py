# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

from archon_copilot.descriptor import build_descriptor
from schema_helpers import load_schema, pinned_protocol


def test_descriptor_validates_against_pinned_schema() -> None:
    descriptor = build_descriptor()

    load_schema("ProviderPluginDescriptor").validate(descriptor)


def test_descriptor_identity_and_protocol() -> None:
    descriptor = build_descriptor()

    assert descriptor["protocol"] == pinned_protocol()
    assert descriptor["id"] == "github-copilot"
    assert descriptor["displayName"] == "GitHub Copilot"


def test_descriptor_declares_static_github_copilot_credential_spec() -> None:
    credentials = build_descriptor()["credentials"]

    assert credentials["kind"] == "static"
    assert credentials["specs"] == [
        {
            "vendor": "github-copilot",
            "displayName": "GitHub Copilot",
            "kinds": ["subscription", "ambient"],
            "envVars": ["COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"],
        }
    ]


def test_descriptor_declares_best_effort_structured_output_without_correction() -> None:
    capabilities: dict[str, Any] = build_descriptor()["capabilities"]

    assert capabilities["structuredOutput"] == "best-effort"
    assert "structuredOutputCorrection" not in capabilities


def test_descriptor_declares_only_honest_capabilities() -> None:
    capabilities: dict[str, Any] = build_descriptor()["capabilities"]

    assert not capabilities.get("sessionFork")
    for name in ("hooks", "mcp", "skills", "costControl", "costReporting"):
        assert capabilities[name] is False
    assert capabilities["structuredOutput"] in {"best-effort", False}


def test_descriptor_declares_protected_paths_config_and_no_tool_lists() -> None:
    descriptor = build_descriptor()
    capabilities: dict[str, Any] = descriptor["capabilities"]

    assert "protectedPaths" in str(descriptor["configSchema"])
    for name in ("allowedTools", "deniedTools", "tools"):
        assert name not in capabilities


def test_descriptor_declares_enforced_turn_capabilities() -> None:
    capabilities: dict[str, Any] = build_descriptor()["capabilities"]

    assert capabilities["backgroundWork"] == "unobserved"
    for name in (
        "envInjection",
        "effortControl",
        "stopReasonReporting",
        "resolvedModelReporting",
    ):
        assert capabilities[name] is True
    assert capabilities["sessionResume"] is True
    for name in ("agents", "toolRestrictions", "nativeTools"):
        assert capabilities[name] is False


def test_descriptor_config_schema_properties() -> None:
    config_schema = build_descriptor()["configSchema"]

    assert set(config_schema) == {
        "model",
        "reasoningEffort",
        "cliPath",
        "protectedPaths",
    }
    assert config_schema["model"]["type"] == "string"
    assert config_schema["reasoningEffort"]["type"] == "string"
    assert "enum" in config_schema["reasoningEffort"]
    assert config_schema["cliPath"]["type"] == "string"
    assert config_schema["protectedPaths"] == {
        "type": "array",
        "items": {"type": "string"},
    }
