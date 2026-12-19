# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Helpers that read the pinned contract schema."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator

CONTRACT_DIR = Path(__file__).resolve().parents[1] / "contract"


def schema_defs() -> dict[str, object]:
    """Return the ``$defs`` of the pinned schema."""
    root = json.loads(
        (CONTRACT_DIR / "provider-contract.schema.json").read_text(encoding="utf-8")
    )
    defs: dict[str, object] = root["$defs"]
    return defs


def load_schema(definition: str) -> Draft202012Validator:
    """Return a validator for one ``$defs`` entry of the pinned schema."""
    root = json.loads(
        (CONTRACT_DIR / "provider-contract.schema.json").read_text(encoding="utf-8")
    )
    root["$ref"] = f"#/$defs/{definition}"
    return Draft202012Validator(root)


def pinned_protocol() -> int:
    """Return the protocol number recorded in ``contract/PIN.md``."""
    text = (CONTRACT_DIR / "PIN.md").read_text(encoding="utf-8")
    line = next(x for x in text.splitlines() if "PROVIDER_PLUGIN_PROTOCOL" in x)
    return int(line.split("`")[3])
