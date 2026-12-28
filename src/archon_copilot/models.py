# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Model listing: SDK model info mapped to the contract's model shape."""

from typing import Any

from archon_copilot.contract_models import (
    Model1,
    ProviderListModelsRequest,
    ProviderListModelsResponse,
    ProviderResolveCredentialModelRequest,
    ProviderResolveCredentialModelResponse,
    UserCredentials,
)
from archon_copilot.credentials import (
    CopilotClientFactory,
    FailureClass,
    ModelInfoLike,
    classify_exception,
    describe_failure,
    is_enabled,
    probe_client,
    read_cli_path,
)

VENDOR = "github-copilot"


def to_model(info: ModelInfoLike) -> Model1:
    """Map an SDK model to the contract model; reasoning levels only if present."""
    payload: dict[str, Any] = {"id": info.id, "label": info.name}
    if info.supported_reasoning_efforts is not None:
        payload["reasoningLevels"] = list(info.supported_reasoning_efforts)
    return Model1.model_validate(payload)


def find_host_token(request: ProviderListModelsRequest) -> str | None:
    """Return the host-supplied Copilot token, if the host sent one.

    Only the ``userCredentials`` path is wired; ``_archon/current_credential``
    is not needed because neither method carries a session id.
    """
    for credential in request.userCredentials or []:
        if isinstance(credential, UserCredentials) and credential.vendor == VENDOR:
            return credential.key
    return None


def _response(payload: dict[str, Any]) -> ProviderListModelsResponse:
    return ProviderListModelsResponse.model_validate(payload)


async def resolve_credential_model(
    request: ProviderResolveCredentialModelRequest,
    factory: CopilotClientFactory,  # noqa: ARG001
) -> ProviderResolveCredentialModelResponse:
    """Pass the requested model through; Copilot ids need no per-credential mapping."""
    payload: dict[str, Any] = {}
    if request.model:
        payload["model"] = request.model
    return ProviderResolveCredentialModelResponse.model_validate(payload)


async def list_models(
    request: ProviderListModelsRequest, factory: CopilotClientFactory
) -> ProviderListModelsResponse:
    """List the models the Copilot runtime offers, or why it cannot."""
    try:
        probe = await probe_client(
            factory,
            cli_path=read_cli_path(request.assistantConfig),
            github_token=find_host_token(request),
        )
        if not probe.is_authenticated:
            return _response({"state": "not_connected"})
        models = [to_model(info) for info in probe.models if is_enabled(info)]
    except Exception as exc:  # noqa: BLE001
        failure = classify_exception(exc)
        if failure is FailureClass.UNSUPPORTED:
            return _response({"state": "unsupported"})
        return _response({"state": "failed", "reason": describe_failure(failure, exc)})

    return _response(
        {
            "state": "models",
            "models": [model.model_dump(exclude_none=True) for model in models],
        }
    )
