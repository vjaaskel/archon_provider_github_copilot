# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import hashlib
import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "make_checksums.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_checksums", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULE = _load()


def _populate(directory: Path) -> None:
    for name in MODULE.EXPECTED_ASSETS:
        (directory / name).write_bytes(name.encode())


def test_sha256sum_format_and_order(tmp_path: Path) -> None:
    _populate(tmp_path)
    (tmp_path / "unrelated.txt").write_text("x")

    output = MODULE.make_checksums(tmp_path)

    lines = output.read_text(encoding="utf-8").splitlines()
    assert [line.split("  ", 1)[1] for line in lines] == sorted(MODULE.EXPECTED_ASSETS)
    for line in lines:
        assert re.fullmatch(r"[0-9a-f]{64}  \S+", line)
    first_name = sorted(MODULE.EXPECTED_ASSETS)[0]
    digest = hashlib.sha256(first_name.encode()).hexdigest()
    assert lines[0] == f"{digest}  {first_name}"


def test_rerun_excludes_checksums_file_and_is_deterministic(tmp_path: Path) -> None:
    _populate(tmp_path)
    first = MODULE.make_checksums(tmp_path).read_text(encoding="utf-8")
    second = MODULE.make_checksums(tmp_path).read_text(encoding="utf-8")

    assert first == second
    assert "checksums.txt" not in first


def test_missing_asset_fails(tmp_path: Path) -> None:
    _populate(tmp_path)
    (tmp_path / MODULE.EXPECTED_ASSETS[0]).unlink()

    with pytest.raises(FileNotFoundError, match=MODULE.EXPECTED_ASSETS[0]):
        MODULE.make_checksums(tmp_path)
    assert not (tmp_path / "checksums.txt").exists()
