# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Setup diagnosis: CLI, sign-in and models, reported as separate checks.

Messages and remedies are fixed text plus the model count; nothing from an
exception, token, prompt or raw CLI output is ever included.
"""

import shutil
from collections.abc import Callable
from pathlib import Path

from archon_copilot.contract_models import (
    Check,
    ProviderDiagnoseRequest,
    ProviderDiagnoseResponse,
    Status4,
)
from archon_copilot.credentials import (
    CliPathSource,
    CopilotClientFactory,
    is_enabled,
    probe_client,
    resolve_cli_path,
)

_SET_PATH = (
    "set cliPath in the assistant config or the COPILOT_CLI_PATH environment variable"
)
_INSTALL = f"Install the GitHub Copilot CLI, or {_SET_PATH}."
_FIX_PATH = "Fix the configured Copilot CLI path (cliPath or COPILOT_CLI_PATH)."
_SIGN_IN = "Sign in with the Copilot CLI (run `copilot` and use /login)."
_CHECK_RUNTIME = "Check that the Copilot CLI starts and is signed in, then retry."
_NO_MODELS = "Enable a Copilot model for this account, then retry."

_CLI = ("cli", "Copilot CLI")
_AUTH = ("auth", "Copilot sign-in")
_MODELS = ("models", "Copilot models")


def _check(
    ids: tuple[str, str], status: Status4, message: str, remedy: str | None = None
) -> Check:
    return Check(id=ids[0], label=ids[1], status=status, message=message, remedy=remedy)


def _is_file(path: str) -> bool:
    return Path(path).is_file()


def _skipped(ids: tuple[str, str], reason: str) -> Check:
    return _check(ids, Status4.skip, f"Skipped: {reason}")


async def diagnose(
    request: ProviderDiagnoseRequest,
    factory: CopilotClientFactory,
    *,
    which: Callable[[str], str | None] = shutil.which,
) -> ProviderDiagnoseResponse:
    """Run the three setup checks in order; later ones skip after a failure."""
    resolved = resolve_cli_path(request.assistantConfig, which=which)
    if resolved is None:
        return ProviderDiagnoseResponse(
            checks=[
                _check(_CLI, Status4.fail, "Copilot CLI was not found", _INSTALL),
                _skipped(_AUTH, "the Copilot CLI is unavailable"),
                _skipped(_MODELS, "the Copilot CLI is unavailable"),
            ]
        )
    if resolved.source is not CliPathSource.PATH and not _is_file(resolved.path):
        return ProviderDiagnoseResponse(
            checks=[
                _check(
                    _CLI,
                    Status4.fail,
                    "The configured Copilot CLI path is not a file",
                    _FIX_PATH,
                ),
                _skipped(_AUTH, "the Copilot CLI is unavailable"),
                _skipped(_MODELS, "the Copilot CLI is unavailable"),
            ]
        )

    cli_ok = _check(_CLI, Status4.ok, "Copilot CLI found")
    try:
        # A PATH hit is not passed on: sessions use the SDK's own runtime then,
        # and the diagnosis must probe the runtime that sessions will use.
        explicit = None if resolved.source is CliPathSource.PATH else resolved.path
        probe = await probe_client(factory, cli_path=explicit)
    except Exception:  # noqa: BLE001
        return ProviderDiagnoseResponse(
            checks=[
                cli_ok,
                _check(
                    _AUTH,
                    Status4.fail,
                    "The Copilot runtime could not be queried",
                    _CHECK_RUNTIME,
                ),
                _skipped(_MODELS, "sign-in could not be verified"),
            ]
        )
    if not probe.is_authenticated:
        return ProviderDiagnoseResponse(
            checks=[
                cli_ok,
                _check(_AUTH, Status4.fail, "Not signed in to Copilot", _SIGN_IN),
                _skipped(_MODELS, "not signed in"),
            ]
        )
    count = sum(1 for model in probe.models if is_enabled(model))
    models = (
        _check(_MODELS, Status4.ok, f"{count} Copilot models available")
        if count
        else _check(_MODELS, Status4.fail, "No Copilot models available", _NO_MODELS)
    )
    return ProviderDiagnoseResponse(
        checks=[cli_ok, _check(_AUTH, Status4.ok, "Signed in to Copilot"), models]
    )
