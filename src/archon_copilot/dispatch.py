# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""JSON-RPC routing and error mapping."""

import json
from typing import Any, Protocol

from pydantic import ConfigDict, ValidationError

from archon_copilot.contract_models import (
    ProviderInitializeRequest,
    ProviderRpcMessage,
    ProviderRpcMessage1,
)
from archon_copilot.descriptor import (
    ACP_PROTOCOL_VERSION,
    PROTOCOL,
    build_initialize_result,
)
from archon_copilot.framing import Message, Oversized
from archon_copilot.logging import LogEvent, LogLevel

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602


class LogSink(Protocol):
    """Receives protocol-event logs."""

    async def emit(self, level: LogLevel, event: LogEvent) -> None:
        """Emit one log entry."""


class StrictInitializeRequest(ProviderInitializeRequest):
    """Initialize params that reject keys the schema does not declare."""

    model_config = ConfigDict(extra="forbid")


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

    def __init__(self, log: LogSink) -> None:
        self._log = log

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
            return await self._handle_request(raw["id"], envelope.method, raw)
        return None  # notifications and host responses need no reply

    async def _handle_request(
        self, request_id: object, method: str, raw: dict[str, Any]
    ) -> bytes:
        if method != "initialize":
            await self._log.emit(LogLevel.WARN, LogEvent.UNKNOWN_METHOD)
            return _error(request_id, METHOD_NOT_FOUND, "Method not found")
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
