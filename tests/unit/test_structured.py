# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from typing import Any

import pytest

from archon_copilot.structured import (
    check_schema,
    schema_unmet_failure,
    validate_response,
)

OBJECT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"a": {"type": "integer"}},
    "required": ["a"],
}


@pytest.mark.parametrize(
    ("text", "schema", "value"),
    [
        ('{"a": 1}', OBJECT_SCHEMA, {"a": 1}),
        ("[1, 2]", {"type": "array", "items": {"type": "integer"}}, [1, 2]),
        ('"hi"', {"type": "string"}, "hi"),
        ("3.5", {"type": "number"}, 3.5),
        ("true", {"type": "boolean"}, True),
        ('  {"a": 1}\n', OBJECT_SCHEMA, {"a": 1}),
    ],
)
def test_conforming_value_is_returned(
    text: str, schema: dict[str, Any], value: object
) -> None:
    outcome = validate_response(text, schema)

    assert outcome.ok is True
    assert outcome.value == value
    assert outcome.reason is None


def test_boolean_is_not_a_number() -> None:
    outcome = validate_response("true", {"type": "number"})

    assert outcome.ok is False
    assert outcome.reason == "schema_violation"


@pytest.mark.parametrize(
    "text",
    ["here you go", '```json\n{"a": 1}\n```', '{"a": 1} thanks', '{"a": 1'],
)
def test_text_that_is_not_one_json_value_is_not_json(text: str) -> None:
    assert validate_response(text, OBJECT_SCHEMA).reason == "not_json"


@pytest.mark.parametrize("text", ["", "  \n\t"])
def test_blank_text_is_empty(text: str) -> None:
    assert validate_response(text, OBJECT_SCHEMA).reason == "empty"


@pytest.mark.parametrize("text", ['{"a": "x"}', "{}", "[]"])
def test_non_conforming_value_is_schema_violation(text: str) -> None:
    outcome = validate_response(text, OBJECT_SCHEMA)

    assert outcome.ok is False
    assert outcome.reason == "schema_violation"
    assert outcome.value is None


def test_invalid_schema_is_reported() -> None:
    bad: dict[str, Any] = {"type": "nonsense"}

    assert check_schema(bad).reason == "schema_invalid"
    assert check_schema(OBJECT_SCHEMA).ok is True
    assert validate_response('{"a": 1}', bad).reason == "schema_invalid"


def test_failure_evidence_is_a_fixed_token() -> None:
    failure = schema_unmet_failure("not_json")

    assert failure.class_.value == "schema_unmet"
    assert failure.evidence == "schema_unmet;reason=not_json"
