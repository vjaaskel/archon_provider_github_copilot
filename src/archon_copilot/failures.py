# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Classify ``session.error`` events into contract failures from structured fields."""

from typing import Any

from archon_copilot.contract_models import Class, ProviderFailure

MAX_RETRY_AFTER_MS = 9007199254740991

# Matched case-insensitively against error_type and error_code, never the message.
_AUTH = frozenset(
    {"authentication", "authorization", "auth", "no-account", "no_account"}
)
_QUOTA = frozenset({"quota", "quota_exceeded", "quota_exhausted", "quota-exceeded"})
_RATE = frozenset({"rate_limit", "rate-limit", "rate_limited", "rate-limited"})
_CONFIG = frozenset(
    {"configuration", "config", "misconfigured", "startup", "invalid_configuration"}
)
_STATUS_CLASS = {401: Class.auth, 403: Class.auth, 429: Class.rate_limited}


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _status(data: Any) -> int | None:  # noqa: ANN401
    value = getattr(data, "status_code", None)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _classify(types: set[str], status: int | None) -> Class:
    if types & _AUTH:
        return Class.auth
    if types & _QUOTA:
        return Class.quota_exhausted
    if types & _RATE:
        return Class.rate_limited
    if types & _CONFIG:
        return Class.misconfigured
    return _STATUS_CLASS.get(status or 0, Class.unknown)


def _evidence(
    error_type: str | None, error_code: str | None, status: int | None
) -> str:
    parts = [
        f"{name}={value}"
        for name, value in (
            ("errorType", error_type),
            ("errorCode", error_code),
            ("status", status),
        )
        if value is not None
    ]
    return ";".join(parts) or "errorType=unknown"


def _retry_after(data: Any) -> int | None:  # noqa: ANN401
    value = getattr(data, "retry_after_ms", None)
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= MAX_RETRY_AFTER_MS else None


def classify_error(data: Any) -> ProviderFailure:  # noqa: ANN401
    """Classify the data of a ``session.error`` event; ``message`` is never read."""
    error_type = _text(getattr(data, "error_type", None))
    error_code = _text(getattr(data, "error_code", None))
    status = _status(data)
    types = {value.lower() for value in (error_type, error_code) if value}
    failure_class = _classify(types, status)
    retry_after = _retry_after(data) if failure_class is Class.rate_limited else None
    return ProviderFailure.model_validate(
        {
            "class": failure_class,
            "retryAfterMs": retry_after,
            "evidence": _evidence(error_type, error_code, status),
        }
    )


def stream_ended() -> ProviderFailure:
    """Failure for a turn whose stream ended without an idle or error event."""
    return ProviderFailure.model_validate(
        {"class": Class.transient, "evidence": "stream_ended_without_result"}
    )
