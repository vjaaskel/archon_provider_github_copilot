# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import pytest
from copilot._jsonrpc import JsonRpcError, ProcessExitedError
from pytest_mock import MockerFixture

from archon_copilot.credentials import (
    FailureClass,
    classify_exception,
    describe_failure,
)


@pytest.mark.parametrize(
    "exc",
    [
        ProcessExitedError("x"),
        OSError("x"),
        TimeoutError("x"),
        RuntimeError("x"),
        JsonRpcError(-32000, "x"),
        ValueError("x"),
    ],
)
def test_classify_exception_transient_types_are_transient(exc: Exception) -> None:
    assert classify_exception(exc) is FailureClass.TRANSIENT


def test_classify_exception_method_not_found_is_unsupported() -> None:
    assert classify_exception(JsonRpcError(-32601, "x")) is FailureClass.UNSUPPORTED


def test_classify_exception_auth_code_is_unusable(mocker: MockerFixture) -> None:
    mocker.patch("archon_copilot.credentials.AUTH_FORBIDDEN_CODES", frozenset({-32003}))

    assert classify_exception(JsonRpcError(-32003, "x")) is FailureClass.UNUSABLE


def test_classify_exception_ignores_message_text() -> None:
    exc = JsonRpcError(-32000, "not authenticated, forbidden, no seat")

    assert classify_exception(exc) is FailureClass.TRANSIENT


def test_describe_failure_includes_type_and_code_but_not_message() -> None:
    text = describe_failure(
        FailureClass.TRANSIENT, JsonRpcError(-32000, "SECRET-MESSAGE")
    )

    assert "JsonRpcError" in text
    assert "-32000" in text
    assert "SECRET-MESSAGE" not in text


def test_describe_failure_without_exception_is_non_empty() -> None:
    assert all(describe_failure(failure) for failure in FailureClass)
