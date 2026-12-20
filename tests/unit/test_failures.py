# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

import pytest

from archon_copilot.contract_models import Class
from archon_copilot.failures import classify_error, stream_ended
from fakes import error


def classify(**kwargs: Any) -> tuple[Class, int | None, str]:  # noqa: ANN401
    failure = classify_error(error(**kwargs).data)
    return failure.class_, failure.retryAfterMs, failure.evidence


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"error_type": "authentication"}, Class.auth),
        ({"error_type": "query", "error_code": "no-account"}, Class.auth),
        ({"error_type": "query", "status_code": 401}, Class.auth),
        ({"error_type": "query", "status_code": 403}, Class.auth),
        ({"error_type": "quota"}, Class.quota_exhausted),
        ({"error_type": "rate_limit"}, Class.rate_limited),
        ({"error_type": "query", "status_code": 429}, Class.rate_limited),
        ({"error_type": "configuration"}, Class.misconfigured),
        ({"error_type": "query", "status_code": 413}, Class.unknown),
        ({"error_type": "query"}, Class.unknown),
    ],
)
def test_classes(kwargs: dict[str, object], expected: Class) -> None:
    assert classify(**kwargs)[0] is expected


def test_retry_after_only_when_valid_for_rate_limit() -> None:
    assert classify(error_type="rate_limit", retry_after_ms=3000)[1] == 3000
    assert classify(error_type="rate_limit")[1] is None
    assert classify(error_type="rate_limit", retry_after_ms=-1)[1] is None
    assert classify(error_type="rate_limit", retry_after_ms="soon")[1] is None
    assert classify(error_type="rate_limit", retry_after_ms=2**60)[1] is None
    assert classify(error_type="authentication", retry_after_ms=3000)[1] is None


def test_evidence_uses_structured_fields_only() -> None:
    first = classify(message="SECRET-ONE", error_type="rate_limit", status_code=429)
    second = classify(message="other", error_type="rate_limit", status_code=429)

    assert first == second
    assert first[2] == "errorType=rate_limit;status=429"
    assert "SECRET" not in first[2]


def test_too_large_code_is_named_in_evidence() -> None:
    _, _, evidence = classify(error_type="query", error_code="too_large")

    assert "too_large" in evidence


def test_stream_ended_is_transient() -> None:
    failure = stream_ended()

    assert failure.class_ is Class.transient
    assert failure.evidence == "stream_ended_without_result"
