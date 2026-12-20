# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Local validation of a response against the requested JSON Schema."""

import json
from dataclasses import dataclass
from typing import Any, Literal

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError

from archon_copilot.contract_models import Class, ProviderFailure

Reason = Literal["not_json", "empty", "schema_violation", "schema_invalid"]


@dataclass
class ValidationOutcome:
    """Result of validating one response; ``reason`` is set when not ``ok``."""

    ok: bool
    value: Any = None
    reason: Reason | None = None


def check_schema(schema: dict[str, Any]) -> ValidationOutcome:
    """Return whether ``schema`` is itself a valid JSON Schema."""
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError:
        return ValidationOutcome(ok=False, reason="schema_invalid")
    return ValidationOutcome(ok=True)


def validate_response(text: str, schema: dict[str, Any]) -> ValidationOutcome:
    """Validate that ``text`` is exactly one JSON value conforming to ``schema``.

    No fence or prose stripping is done. Failures carry only a fixed reason,
    never exception messages or response values.
    """
    if not check_schema(schema).ok:
        return ValidationOutcome(ok=False, reason="schema_invalid")
    if not text.strip():
        return ValidationOutcome(ok=False, reason="empty")
    try:
        value = json.loads(text)
    except ValueError:
        return ValidationOutcome(ok=False, reason="not_json")
    try:
        Draft202012Validator(schema).validate(value)
    except ValidationError:
        return ValidationOutcome(ok=False, reason="schema_violation")
    return ValidationOutcome(ok=True, value=value)


def schema_unmet_failure(reason: Reason) -> ProviderFailure:
    """Build the typed failure for a response that did not meet the schema."""
    return ProviderFailure.model_validate(
        {"class": Class.schema_unmet, "evidence": f"schema_unmet;reason={reason}"}
    )
