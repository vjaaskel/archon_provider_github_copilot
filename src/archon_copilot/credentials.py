# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Credential probing against the Copilot runtime and failure classification.

No credential is stored, refreshed or logged here. A host-supplied token lives
only in the arguments of one probe and is handed to the SDK client in memory.
"""

import asyncio
import contextlib
import os
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from archon_copilot.contract_models import (
    ProviderCheckCredentialRequest,
    ProviderCheckCredentialResponse,
)

DEFAULT_TIMEOUT_SECONDS = 10
METHOD_NOT_FOUND_CODE = -32601
# Not documented by the SDK; fill in after observing a real runtime.
AUTH_FORBIDDEN_CODES: frozenset[int] = frozenset()
_POLICY_DISABLED = "disabled"
CLI_PATH_ENV = "COPILOT_CLI_PATH"


class PolicyLike(Protocol):
    """The part of an SDK model policy that this provider reads."""

    @property
    def state(self) -> str:
        """Return ``enabled``, ``disabled`` or ``unconfigured``."""


class ModelInfoLike(Protocol):
    """The part of an SDK ``ModelInfo`` that this provider reads."""

    @property
    def id(self) -> str:
        """Return the model identifier."""

    @property
    def name(self) -> str:
        """Return the display name."""

    @property
    def policy(self) -> PolicyLike | None:
        """Return the policy, if any."""

    @property
    def supported_reasoning_efforts(self) -> Sequence[str] | None:
        """Return the reasoning levels, if the model has any."""


class AuthStatusLike(Protocol):
    """The part of an SDK auth status that this provider reads."""

    @property
    def isAuthenticated(self) -> bool:  # noqa: N802
        """Return whether the runtime has usable authentication."""


class SessionLike(Protocol):
    """The subset of the SDK ``CopilotSession`` that this provider uses."""

    @property
    def session_id(self) -> str:
        """Return the Copilot session id."""

    def on(self, handler: Callable[[Any], None]) -> Callable[[], None]:
        """Subscribe to session events; return the unsubscribe function."""

    async def send(
        self, prompt: str, *, response_schema: dict[str, Any] | None = None
    ) -> str:
        """Start a turn without waiting for it to finish."""

    async def abort(self) -> None:
        """Abort the turn in progress."""

    async def disconnect(self) -> None:
        """Release the session."""


class ForkResultLike(Protocol):
    """The part of an SDK fork result that this provider reads."""

    @property
    def session_id(self) -> str:
        """Return the id of the new forked session."""


class SessionsApiLike(Protocol):
    """The experimental session RPC group of the SDK client."""

    async def fork(self, params: Any) -> ForkResultLike:  # noqa: ANN401
        """Create a new session holding a copy of a persisted session."""


class RpcLike(Protocol):
    """The typed server RPC of the SDK client."""

    @property
    def sessions(self) -> SessionsApiLike:
        """Return the session RPC group."""


class CopilotClientLike(Protocol):
    """The subset of the SDK ``CopilotClient`` that this provider uses."""

    async def start(self) -> None:
        """Start the runtime."""

    async def stop(self) -> None:
        """Stop the runtime."""

    async def force_stop(self) -> None:
        """Stop the runtime without waiting for a graceful exit."""

    async def create_session(  # noqa: PLR0913
        self,
        *,
        on_permission_request: Any,  # noqa: ANN401
        model: Any = None,  # noqa: ANN401
        reasoning_effort: Any = None,  # noqa: ANN401
        system_message: Any = None,  # noqa: ANN401
        working_directory: Any = None,  # noqa: ANN401
        streaming: Any = None,  # noqa: ANN401
    ) -> SessionLike:
        """Create a conversation session."""

    async def resume_session(  # noqa: PLR0913
        self,
        session_id: str,
        *,
        on_permission_request: Any,  # noqa: ANN401
        model: Any = None,  # noqa: ANN401
        reasoning_effort: Any = None,  # noqa: ANN401
        system_message: Any = None,  # noqa: ANN401
        working_directory: Any = None,  # noqa: ANN401
        streaming: Any = None,  # noqa: ANN401
    ) -> SessionLike:
        """Resume an earlier conversation session."""

    @property
    def rpc(self) -> RpcLike:
        """Return the typed server RPC (connected clients only)."""

    async def get_session_metadata(self, session_id: str) -> Any | None:  # noqa: ANN401
        """Return the stored metadata of a session, or None if it does not exist."""

    async def get_auth_status(self) -> AuthStatusLike:
        """Return the authentication status."""

    async def list_models(self) -> Sequence[ModelInfoLike]:
        """Return the models the runtime offers."""


class CopilotClientFactory(Protocol):
    """Builds a client from ``CopilotClient`` constructor keyword arguments."""

    def __call__(self, *args: Any, **kwargs: Any) -> CopilotClientLike:  # noqa: ANN401
        """Return a new, not yet started client."""


class FailureClass(StrEnum):
    """Why a probe did not produce a usable answer."""

    NOT_CONNECTED = "not_connected"
    UNUSABLE = "unusable"
    TRANSIENT = "transient"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class AuthProbe:
    """Outcome of one successful runtime interaction."""

    is_authenticated: bool
    models: Sequence[ModelInfoLike]


_PHRASES: dict[FailureClass, str] = {
    FailureClass.NOT_CONNECTED: "The Copilot runtime is not authenticated",
    FailureClass.UNUSABLE: "Authenticated, but no usable Copilot models are available",
    FailureClass.TRANSIENT: "The Copilot runtime check failed",
    FailureClass.UNSUPPORTED: "The Copilot runtime does not support this request",
}


def _find_rpc_code(exc: BaseException) -> int | None:
    # The SDK import is slow; defer it so the handshake starts quickly.
    from copilot._jsonrpc import JsonRpcError  # noqa: PLC0415

    return exc.code if isinstance(exc, JsonRpcError) else None


def classify_exception(exc: BaseException) -> FailureClass:
    """Classify ``exc`` from its type and JSON-RPC code only, never its text."""
    code = _find_rpc_code(exc)
    if code is None:
        return FailureClass.TRANSIENT
    if code == METHOD_NOT_FOUND_CODE:
        return FailureClass.UNSUPPORTED
    if code in AUTH_FORBIDDEN_CODES:
        return FailureClass.UNUSABLE
    return FailureClass.TRANSIENT


def describe_failure(failure: FailureClass, exc: BaseException | None = None) -> str:
    """Return a fixed, credential-free phrase, plus exception type and code."""
    phrase = _PHRASES[failure]
    if exc is None:
        return phrase
    detail = type(exc).__name__
    code = _find_rpc_code(exc)
    if code is not None:
        detail = f"{detail}, code {code}"
    return f"{phrase} ({detail})"


def build_client(
    factory: CopilotClientFactory,
    cli_path: str | None,
    github_token: str | None,
    env: Mapping[str, str] | None,
) -> CopilotClientLike:
    """Create a client; the token goes only to ``github_token``, never ``env``."""
    options: dict[str, Any] = {}
    if cli_path:
        from copilot import StdioRuntimeConnection  # noqa: PLC0415

        options["connection"] = StdioRuntimeConnection(path=cli_path)
    if github_token:
        options["github_token"] = github_token
    else:
        options["use_logged_in_user"] = True
    if env:
        options["env"] = dict(env)
    return factory(**options)


async def probe_client(
    factory: CopilotClientFactory,
    *,
    cli_path: str | None = None,
    github_token: str | None = None,
    env: Mapping[str, str] | None = None,
) -> AuthProbe:
    """Ask the runtime for auth status and models, bounded by a timeout.

    The client is always stopped. Failures propagate for classification.
    """
    client = build_client(factory, cli_path, github_token, env)
    try:
        async with asyncio.timeout(DEFAULT_TIMEOUT_SECONDS):
            await client.start()
            status = await client.get_auth_status()
            if not status.isAuthenticated:
                return AuthProbe(is_authenticated=False, models=())
            return AuthProbe(is_authenticated=True, models=await client.list_models())
    finally:
        with contextlib.suppress(Exception):
            async with asyncio.timeout(DEFAULT_TIMEOUT_SECONDS):
                await client.stop()


def is_enabled(model: ModelInfoLike) -> bool:
    """Return whether policy leaves ``model`` available."""
    return model.policy is None or model.policy.state != _POLICY_DISABLED


def read_config_str(config: Mapping[str, Any] | None, key: str) -> str | None:
    """Return ``config[key]`` when it is a non-empty string."""
    if not config:
        return None
    value = config.get(key)
    text = getattr(value, "root", value)
    return text if isinstance(text, str) and text else None


def read_config_list(
    node_config: Mapping[str, Any] | None,
    assistant_config: Mapping[str, Any] | None,
    key: str,
) -> list[Any]:
    """Return the list under ``key`` from node config, else assistant config.

    A value that is not a list raises ``TypeError``; a missing key yields ``[]``.
    """
    for config in (node_config, assistant_config):
        if not config or key not in config:
            continue
        value = getattr(config[key], "root", config[key])
        if value is None:
            continue
        if not isinstance(value, list):
            raise TypeError(key)
        return [getattr(item, "root", item) for item in value]
    return []


class CliPathSource(StrEnum):
    """Where a resolved Copilot CLI path came from, in precedence order."""

    CONFIG = "config"
    ENV = "env"
    PATH = "path"


@dataclass(frozen=True)
class ResolvedCliPath:
    """A Copilot CLI location and the source that supplied it."""

    path: str
    source: CliPathSource


def resolve_cli_path(
    assistant_config: Mapping[str, Any] | None,
    *,
    env: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] = shutil.which,
    search_path: bool = True,
) -> ResolvedCliPath | None:
    """Resolve the CLI: ``assistantConfig.cliPath`` > ``COPILOT_CLI_PATH`` > ``PATH``.

    Empty values are ignored. ``search_path=False`` skips the ``PATH`` lookup.
    """
    configured = read_config_str(assistant_config, "cliPath")
    if configured:
        return ResolvedCliPath(configured, CliPathSource.CONFIG)
    from_env = (os.environ if env is None else env).get(CLI_PATH_ENV)
    if from_env:
        return ResolvedCliPath(from_env, CliPathSource.ENV)
    if search_path and (found := which("copilot")):
        return ResolvedCliPath(found, CliPathSource.PATH)
    return None


def read_cli_path(assistant_config: Mapping[str, Any] | None) -> str | None:
    """Return the explicitly configured CLI path (config, then env var).

    ``PATH`` is left to the SDK's default runtime lookup.
    """
    resolved = resolve_cli_path(assistant_config, search_path=False)
    return resolved.path if resolved else None


def _status(state: str, evidence: str | None = None) -> ProviderCheckCredentialResponse:
    payload: dict[str, Any] = {"state": state, "source": "native"}
    if evidence is not None:
        payload["evidence"] = evidence
    return ProviderCheckCredentialResponse.model_validate(payload)


def _failure_status(exc: BaseException) -> ProviderCheckCredentialResponse:
    failure = classify_exception(exc)
    state = "unusable" if failure is FailureClass.UNUSABLE else "check_failed"
    return _status(state, describe_failure(failure, exc))


async def check_credential(
    request: ProviderCheckCredentialRequest, factory: CopilotClientFactory
) -> ProviderCheckCredentialResponse:
    """Report whether the Copilot runtime is ready for use."""
    try:
        probe = await probe_client(
            factory,
            cli_path=read_cli_path(request.assistantConfig),
            env=request.env,
        )
    except Exception as exc:  # noqa: BLE001
        return _failure_status(exc)

    if not probe.is_authenticated:
        return _status("not_connected")
    if not any(is_enabled(model) for model in probe.models):
        return _status("unusable", describe_failure(FailureClass.UNUSABLE))
    return _status("usable")
