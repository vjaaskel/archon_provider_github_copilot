# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""JSON-RPC routing and error mapping."""

import json
import re
import time
from collections.abc import Awaitable, Callable
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, ValidationError

from archon_copilot.contract_models import (
    ProviderCancelNotification,
    ProviderCheckCredentialRequest,
    ProviderDiagnoseRequest,
    ProviderInitializeRequest,
    ProviderListModelsRequest,
    ProviderNewSessionRequest,
    ProviderPromptRequest,
    ProviderResolveCredentialModelRequest,
    ProviderRpcMessage,
    ProviderRpcMessage1,
    ProviderRpcMessage2,
)
from archon_copilot.credentials import CopilotClientFactory, check_credential
from archon_copilot.descriptor import (
    ACP_PROTOCOL_VERSION,
    PROTOCOL,
    build_initialize_result,
)
from archon_copilot.diagnose import diagnose
from archon_copilot.framing import Message, Oversized
from archon_copilot.logging import LogEvent, LogLevel
from archon_copilot.models import list_models, resolve_credential_model
from archon_copilot.sessions import (
    InvalidConfigError,
    SessionBusyError,
    SessionCreateError,
    SessionManager,
    UnknownSessionError,
    UnsupportedRequestError,
)
from archon_copilot.writer import MessageWriter

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

RequestT = TypeVar("RequestT", bound=BaseModel)

_INVALID_PARAMS_MESSAGES: dict[type[Exception], str] = {
    UnknownSessionError: "Unknown session",
    SessionBusyError: "Session already has a turn",
    UnsupportedRequestError: "Unsupported request",
    InvalidConfigError: "Invalid configuration",
}


class DiscardWriter:
    """Writer used when no protocol stream is attached; drops every message."""

    async def write(self, message: bytes) -> None:
        """Drop ``message``."""


class LogSink(Protocol):
    """Receives protocol-event logs."""

    async def emit(self, level: LogLevel, event: LogEvent) -> None:
        """Emit one log entry."""


class StrictInitializeRequest(ProviderInitializeRequest):
    """Initialize params that reject keys the schema does not declare."""

    model_config = ConfigDict(extra="forbid")


class StrictCheckCredentialRequest(ProviderCheckCredentialRequest):
    """Check-credential params that reject undeclared keys."""

    model_config = ConfigDict(extra="forbid")


class StrictDiagnoseRequest(ProviderDiagnoseRequest):
    """Diagnose params that reject undeclared keys."""

    model_config = ConfigDict(extra="forbid")


class StrictListModelsRequest(ProviderListModelsRequest):
    """List-models params that reject undeclared keys."""

    model_config = ConfigDict(extra="forbid")


class StrictResolveCredentialModelRequest(ProviderResolveCredentialModelRequest):
    """Resolve-credential-model params that reject undeclared keys."""

    model_config = ConfigDict(extra="forbid")


_RUNTIME_CALLS: dict[str, tuple[Any, Any]] = {
    "_archon/resolve_credential_model": (
        StrictResolveCredentialModelRequest,
        resolve_credential_model,
    ),
    "_archon/check_credential": (StrictCheckCredentialRequest, check_credential),
    "_archon/diagnose": (StrictDiagnoseRequest, diagnose),
    "_archon/list_models": (StrictListModelsRequest, list_models),
}


_PROTOCOL_METHOD = re.compile(r"(?:_archon|session)/[a-z_]{1,64}")


def _unknown_method_text(method: str) -> str:
    """Name the method only when it is a protocol method, never arbitrary input."""
    if _PROTOCOL_METHOD.fullmatch(method):
        return f"Method not found: {method}"
    return "Method not found"


def _encode(message: dict[str, Any]) -> bytes:
    return json.dumps(message).encode("utf-8")


def _error(request_id: object, code: int, text: str) -> bytes:
    return _encode(
        {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": text}}
    )


def _accept_peer_versions(params: object) -> object:
    """Let a differing peer version through: the host decides on mismatch."""
    if not isinstance(params, dict):
        return params
    normalized = dict(params)
    if isinstance(normalized.get("protocolVersion"), int):
        normalized["protocolVersion"] = ACP_PROTOCOL_VERSION
    meta = normalized.get("clientCapabilities", {})
    archon = meta.get("_meta", {}).get("archon") if isinstance(meta, dict) else None
    if isinstance(archon, dict) and isinstance(archon.get("protocol"), int):
        normalized["clientCapabilities"] = {
            **meta,
            "_meta": {**meta["_meta"], "archon": {**archon, "protocol": PROTOCOL}},
        }
    return normalized


class Dispatcher:
    """Turn one frame into at most one response line."""

    def __init__(
        self,
        log: LogSink,
        factory: CopilotClientFactory,
        writer: MessageWriter | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._log = log
        self._factory = factory
        self._sessions = SessionManager(factory, writer or DiscardWriter(), clock)

    async def shutdown(self) -> None:
        """Cancel running turns and stop every Copilot runtime."""
        await self._sessions.shutdown()

    async def handle(self, frame: Message | Oversized) -> bytes | None:
        """Return the response line for ``frame``, or None for no output."""
        if isinstance(frame, Oversized):
            await self._log.emit(LogLevel.WARN, LogEvent.OVERSIZED_FRAME)
            return _error(None, INVALID_REQUEST, "Message exceeds the size limit")
        try:
            raw = json.loads(frame.data.decode("utf-8"))
        except ValueError:  # includes UnicodeDecodeError
            await self._log.emit(LogLevel.WARN, LogEvent.PARSE_ERROR)
            return _error(None, PARSE_ERROR, "Parse error")
        try:
            envelope = ProviderRpcMessage.model_validate(raw).root
        except ValidationError:
            await self._log.emit(LogLevel.WARN, LogEvent.INVALID_REQUEST)
            return _error(None, INVALID_REQUEST, "Invalid request")
        if isinstance(envelope, ProviderRpcMessage1):
            try:
                return await self._handle_request(raw["id"], envelope.method, raw)
            except Exception:  # noqa: BLE001
                return _error(raw["id"], INTERNAL_ERROR, "Internal error")
        if isinstance(envelope, ProviderRpcMessage2):
            await self._handle_notification(envelope.method, raw)
        return None  # host responses need no reply

    async def _handle_notification(self, method: str, raw: dict[str, Any]) -> None:
        if method != "session/cancel":
            return
        try:
            cancel = ProviderCancelNotification.model_validate(raw.get("params"))
        except ValidationError:
            await self._log.emit(LogLevel.WARN, LogEvent.INVALID_PARAMS)
            return
        await self._sessions.cancel_turn(cancel.sessionId)

    async def _handle_request(
        self, request_id: object, method: str, raw: dict[str, Any]
    ) -> bytes:
        if method == "initialize":
            return await self._initialize(request_id, raw)
        if method in _RUNTIME_CALLS:
            request_model, handler = _RUNTIME_CALLS[method]
            return await self._call(request_id, raw, request_model, handler)
        if method == "session/new":
            return await self._session_call(
                request_id,
                raw,
                ProviderNewSessionRequest,
                self._sessions.create_session,
            )
        if method == "session/prompt":
            return await self._session_call(
                request_id, raw, ProviderPromptRequest, self._sessions.run_turn
            )
        await self._log.emit(LogLevel.WARN, LogEvent.UNKNOWN_METHOD)
        return _error(request_id, METHOD_NOT_FOUND, _unknown_method_text(method))

    async def _session_call(
        self,
        request_id: object,
        raw: dict[str, Any],
        request_model: type[RequestT],
        handler: Callable[[RequestT], Awaitable[BaseModel]],
    ) -> bytes:
        try:
            request = request_model.model_validate(raw.get("params"))
        except ValidationError:
            await self._log.emit(LogLevel.WARN, LogEvent.INVALID_PARAMS)
            return _error(request_id, INVALID_PARAMS, "Invalid params")
        try:
            response = await handler(request)
        except SessionCreateError:
            return _error(request_id, INTERNAL_ERROR, "Could not create the session")
        except tuple(_INVALID_PARAMS_MESSAGES) as error:
            await self._log.emit(LogLevel.WARN, LogEvent.INVALID_PARAMS)
            message = _INVALID_PARAMS_MESSAGES[type(error)]
            return _error(request_id, INVALID_PARAMS, message)
        result = response.model_dump(mode="json", by_alias=True, exclude_none=True)
        return _encode({"jsonrpc": "2.0", "id": request_id, "result": result})

    async def _initialize(self, request_id: object, raw: dict[str, Any]) -> bytes:
        try:
            StrictInitializeRequest.model_validate(
                _accept_peer_versions(raw.get("params"))
            )
        except ValidationError:
            await self._log.emit(LogLevel.WARN, LogEvent.INVALID_PARAMS)
            return _error(request_id, INVALID_PARAMS, "Invalid params")
        return _encode(
            {"jsonrpc": "2.0", "id": request_id, "result": build_initialize_result()}
        )

    async def _call(
        self,
        request_id: object,
        raw: dict[str, Any],
        request_model: type[RequestT],
        handler: Callable[[RequestT, CopilotClientFactory], Awaitable[BaseModel]],
    ) -> bytes:
        try:
            request = request_model.model_validate(raw.get("params", {}))
        except ValidationError:
            await self._log.emit(LogLevel.WARN, LogEvent.INVALID_PARAMS)
            return _error(request_id, INVALID_PARAMS, "Invalid params")
        response = await handler(request, self._factory)
        result = response.model_dump(mode="json", by_alias=True, exclude_none=True)
        return _encode({"jsonrpc": "2.0", "id": request_id, "result": result})
