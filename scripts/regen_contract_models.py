# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Regenerate ``contract_models.py`` from the pinned Archon contract schema."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "contract" / "provider-contract.schema.json"
OUTPUT = ROOT / "src" / "archon_copilot" / "contract_models.py"
HEADER = (
    "# GENERATED from contract/provider-contract.schema.json by "
    "scripts/regen_contract_models.py - do not edit.\n"
)


def main() -> int:
    """Run datamodel-codegen and prepend the license and generated-file headers."""
    command = [
        sys.executable,
        "-m",
        "datamodel_code_generator",
        "--input",
        str(SCHEMA),
        "--input-file-type",
        "jsonschema",
        "--output",
        str(OUTPUT),
        "--output-model-type",
        "pydantic_v2.BaseModel",
        "--target-python-version",
        "3.11",
        "--disable-timestamp",
        "--use-annotated",
        "--formatters",
        "ruff-format",
    ]
    subprocess.run(command, check=True, cwd=ROOT)
    text = OUTPUT.read_text(encoding="utf-8")
    license_lines = (
        (ROOT / ".mit-copyright.txt").read_text(encoding="utf-8").splitlines()
    )
    license_header = "".join(f"# {line}\n" for line in license_lines if line) + "\n"
    OUTPUT.write_text(license_header + HEADER + text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
