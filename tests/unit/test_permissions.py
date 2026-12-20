# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from archon_copilot.permissions import make_permission_handler


def decide(root: Path, **request: Any) -> str:  # noqa: ANN401
    handler = make_permission_handler(str(root))
    return str(handler(SimpleNamespace(**request), {}).kind)


def test_read_inside_working_directory_is_approved(tmp_path: Path) -> None:
    inside = tmp_path / "a.txt"

    assert decide(tmp_path, kind="read", path=str(inside)) == "approve-once"
    assert decide(tmp_path, kind="read", path="sub/b.txt") == "approve-once"


@pytest.mark.parametrize("kind", ["shell", "write", "mcp", "url", "memory", "hook"])
def test_everything_but_reads_is_rejected(tmp_path: Path, kind: str) -> None:
    assert decide(tmp_path, kind=kind, path=str(tmp_path / "a")) == "reject"


def test_read_outside_working_directory_is_rejected(tmp_path: Path) -> None:
    outside = tmp_path.parent / "elsewhere.txt"

    assert decide(tmp_path, kind="read", path=str(outside)) == "reject"
    assert decide(tmp_path, kind="read", path="../elsewhere.txt") == "reject"


def test_read_needing_managed_approval_is_rejected(tmp_path: Path) -> None:
    request = {
        "kind": "read",
        "path": str(tmp_path / "a"),
        "managed_approval_required": True,
    }

    assert decide(tmp_path, **request) == "reject"


def test_request_without_a_path_is_rejected(tmp_path: Path) -> None:
    assert decide(tmp_path, kind="read") == "reject"
