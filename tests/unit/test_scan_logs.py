# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "scan_logs_for_secrets.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("scan_logs_for_secrets", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODULE = _load()


def test_detects_token_and_prompt_text(tmp_path: Path) -> None:
    log = tmp_path / "stderr.log"
    log.write_text("ok\nauth ghp_secret123\nprompt: write a haiku\n", encoding="utf-8")

    leaks = MODULE.find_leaks([log], ["ghp_secret123", "write a haiku"])

    assert leaks == [(log, 0), (log, 1)]


def test_clean_logs_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = tmp_path / "stderr.log"
    log.write_text("nothing here\n", encoding="utf-8")

    assert MODULE.main([str(log), "--needle", "ghp_secret123"]) == 0
    assert capsys.readouterr().err == ""


def test_report_does_not_echo_secret(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = tmp_path / "stderr.log"
    log.write_text("ghp_secret123", encoding="utf-8")

    assert MODULE.main([str(log), "--needle", "ghp_secret123"]) == 1
    assert "ghp_secret123" not in capsys.readouterr().err
