# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""The provider descriptor and the ``initialize`` response."""

from importlib.metadata import PackageNotFoundError, version
from typing import Any

from archon_copilot.contract_models import (
    ProviderInitializeResponse,
    ProviderPluginDescriptor,
)

PROVIDER_ID = "github-copilot"
PROTOCOL = 8
ACP_PROTOCOL_VERSION = 1

_CAPABILITIES: dict[str, Any] = {
    "backgroundWork": "unobserved",
    "sessionResume": True,
    "sessionFork": True,
    "mcp": False,
    "hooks": False,
    "skills": False,
    "plugins": False,
    "agents": False,
    "toolRestrictions": False,
    "structuredOutput": "best-effort",
    "requiresAllPropertiesRequired": False,
    "envInjection": True,
    "costControl": False,
    "costReporting": False,
    "effortControl": True,
    "stopReasonReporting": True,
    "resolvedModelReporting": True,
    "fallbackModel": False,
    "sandbox": False,
    "settingSources": False,
    "nativeTools": False,
    "containerExec": False,
}

_CREDENTIAL_SPEC: dict[str, Any] = {
    "vendor": PROVIDER_ID,
    "displayName": "GitHub Copilot",
    "kinds": ["subscription", "ambient"],
    "envVars": ["COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"],
}

_CONFIG_SCHEMA: dict[str, Any] = {
    "model": {"type": "string"},
    "reasoningEffort": {
        "type": "string",
        "enum": ["low", "medium", "high", "xhigh"],
    },
    "cliPath": {"type": "string"},
    "protectedPaths": {"type": "array", "items": {"type": "string"}},
}


def _package_version() -> str:
    try:
        return version("archon-copilot")
    except PackageNotFoundError:
        return "0.0.0"


def _dump(model: ProviderPluginDescriptor | ProviderInitializeResponse) -> Any:  # noqa: ANN401
    return model.model_dump(mode="json", by_alias=True, exclude_none=True)


def build_descriptor() -> dict[str, Any]:
    """Return the schema-validated provider descriptor as JSON-ready data."""
    descriptor = ProviderPluginDescriptor.model_validate(
        {
            "protocol": PROTOCOL,
            "id": PROVIDER_ID,
            "displayName": "GitHub Copilot",
            "version": _package_version(),
            "capabilities": _CAPABILITIES,
            "credentials": {"kind": "static", "specs": [_CREDENTIAL_SPEC]},
            "configSchema": _CONFIG_SCHEMA,
        }
    )
    result: dict[str, Any] = _dump(descriptor)
    return result


def build_initialize_result() -> dict[str, Any]:
    """Return the ``initialize`` result carrying the descriptor."""
    response = ProviderInitializeResponse.model_validate(
        {
            "protocolVersion": ACP_PROTOCOL_VERSION,
            "agentCapabilities": {"_meta": {"archon": build_descriptor()}},
            "authMethods": [],
        }
    )
    result: dict[str, Any] = _dump(response)
    return result
