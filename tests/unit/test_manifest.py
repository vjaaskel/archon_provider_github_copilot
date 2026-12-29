# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import json
from pathlib import Path

MANIFEST = Path(__file__).resolve().parents[2] / "archon-plugin.json"


def test_manifest_declares_provider() -> None:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))

    assert data["schemaVersion"] == 1
    assert data["kind"] == "provider"
    assert data["name"] == "github-copilot"
    assert data["executable"] == "archon-provider-github-copilot"
    assert data["compatibility"]["archon"] == ">=0.19.0"
