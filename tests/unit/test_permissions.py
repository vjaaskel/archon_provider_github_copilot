# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from archon_copilot.permissions import (
    Decision,
    DenialReason,
    DenialReporter,
    PathPolicy,
    make_permission_handler,
    make_pre_tool_use_hook,
)
from archon_copilot.protected import ProtectedPatterns

PROTECTED = "inventories/**/hosts*"


def policy(root: Path, *patterns: str) -> PathPolicy:
    return PathPolicy(str(root), ProtectedPatterns.parse(list(patterns)))


def reason(decision: Decision) -> DenialReason | None:
    return decision.reason


def shell(root: Path, command: str, *paths: str) -> SimpleNamespace:
    return SimpleNamespace(
        kind="shell",
        full_command_text=command,
        possible_paths=[str(root / p) for p in paths],
    )


def test_paths_inside_are_allowed(tmp_path: Path) -> None:
    subject = policy(tmp_path)

    assert subject.check_path(str(tmp_path / "a.txt")).allowed
    assert subject.check_path("sub/new-file.txt").allowed
    assert subject.check_path(".").allowed


def test_paths_that_escape_are_denied(tmp_path: Path) -> None:
    root = tmp_path / "work"
    root.mkdir()
    subject = policy(root)
    escapes = [
        "../elsewhere.txt",
        "sub/../../elsewhere.txt",
        str(tmp_path / "elsewhere.txt"),
        "..\\elsewhere.txt",
        "\\\\server\\share\\file.txt",
    ]
    if os.name == "nt":
        escapes.append("Z:\\other\\file.txt")

    for path in escapes:
        assert (
            reason(subject.check_path(path)) is DenialReason.OUTSIDE_WORKING_DIRECTORY
        )


@pytest.mark.skipif(os.name != "nt", reason="case folding is Windows-only")
def test_case_variants_inside_are_allowed_on_windows(tmp_path: Path) -> None:
    assert policy(tmp_path).check_path(str(tmp_path).upper() + "\\A.TXT").allowed


def test_symlink_pointing_outside_is_denied(tmp_path: Path) -> None:
    root = tmp_path / "work"
    root.mkdir()
    (tmp_path / "secret").mkdir()
    try:
        (root / "link").symlink_to(tmp_path / "secret", target_is_directory=True)
    except OSError:
        pytest.skip("symlinks need a privilege this account lacks")

    decision = policy(root).check_path("link/file.txt")

    assert reason(decision) is DenialReason.OUTSIDE_WORKING_DIRECTORY


def test_file_requests_inside_are_approved(tmp_path: Path) -> None:
    subject = policy(tmp_path)

    assert subject.check_permission(
        SimpleNamespace(kind="read", path=str(tmp_path / "a"))
    ).allowed
    assert subject.check_permission(
        SimpleNamespace(kind="write", file_name="sub/b.txt")
    ).allowed
    assert subject.check_permission(shell(tmp_path, "ls", "a", "sub/b")).allowed


def test_file_requests_outside_are_denied(tmp_path: Path) -> None:
    root = tmp_path / "work"
    root.mkdir()
    subject = policy(root)
    outside = SimpleNamespace(kind="read", path=str(tmp_path / "x"))

    assert reason(subject.check_permission(outside)) is (
        DenialReason.OUTSIDE_WORKING_DIRECTORY
    )
    assert not subject.check_permission(shell(root, "cat", "../x")).allowed


@pytest.mark.parametrize(
    "request_fields",
    [
        {"kind": "url", "url": "https://example.com"},
        {"kind": "mcp"},
        {"kind": "memory"},
        {"kind": "hook"},
        {"kind": "custom-tool"},
        {"kind": "something-new"},
        {"kind": "read"},
        {"kind": "read", "path": 3},
        {"kind": "shell", "full_command_text": "ls"},
        {"kind": "shell", "full_command_text": "ls", "possible_paths": [1]},
    ],
)
def test_other_or_malformed_requests_are_unevaluable(
    tmp_path: Path, request_fields: dict[str, Any]
) -> None:
    decision = policy(tmp_path).check_permission(SimpleNamespace(**request_fields))

    assert reason(decision) is DenialReason.UNEVALUABLE


def test_managed_approval_requests_are_denied(tmp_path: Path) -> None:
    request = SimpleNamespace(kind="read", path="a", managed_approval_required=True)

    assert not policy(tmp_path).check_permission(request).allowed


async def test_handlers_return_sdk_decisions(tmp_path: Path) -> None:
    subject = policy(tmp_path)
    handler = make_permission_handler(subject)
    hook = make_pre_tool_use_hook(subject)

    allowed = await handler(SimpleNamespace(kind="read", path="a"), {})
    denied = await handler(SimpleNamespace(kind="read", path="../a"), {})

    assert allowed.kind == "approve-once"
    assert denied.kind == "reject"
    assert "a" not in denied.feedback.split()
    assert await hook({"toolName": "view", "toolArgs": {"path": "a"}}, {}) is None
    refusal = await hook({"toolName": "view", "toolArgs": {"path": "../a"}}, {})
    assert refusal is not None
    assert refusal["permissionDecision"] == "deny"
    assert "../a" not in refusal["permissionDecisionReason"]


def test_protected_file_read_is_denied_with_its_pattern(tmp_path: Path) -> None:
    subject = policy(tmp_path, PROTECTED)

    decision = subject.check_permission(
        SimpleNamespace(kind="read", path="inventories/prod/hosts.yml")
    )

    assert reason(decision) is DenialReason.PROTECTED_PATH
    assert decision.pattern == PROTECTED
    assert subject.check_permission(
        SimpleNamespace(kind="read", path="inventories/prod/vars.yml")
    ).allowed


def test_shell_command_mentioning_a_protected_path_is_denied(tmp_path: Path) -> None:
    subject = policy(tmp_path, PROTECTED)
    commands = [
        "cat inventories/prod/hosts.yml",
        'cat "inventories/prod/hosts.yml"; echo done',
        "type inventories\\prod\\hosts.yml",
        "cat 'unterminated inventories/prod/hosts",
        "echo x>inventories/a/hosts",
    ]

    for command in commands:
        decision = subject.check_permission(shell(tmp_path, command))
        assert reason(decision) is DenialReason.PROTECTED_PATH, command


def test_any_protected_argument_denies_the_call(tmp_path: Path) -> None:
    subject = policy(tmp_path, PROTECTED)
    args = {"paths": ["ok.txt", "inventories/x/hosts"], "note": "fine"}

    assert reason(subject.check_args("view", args)) is DenialReason.PROTECTED_PATH
    assert subject.check_args("view", {"paths": ["ok.txt"]}).allowed


def test_without_patterns_only_the_directory_rule_applies(tmp_path: Path) -> None:
    subject = policy(tmp_path)

    assert subject.check_args("bash", {"command": "cat inventories/a/hosts"}).allowed
    assert not subject.check_args("view", {"path": "../a"}).allowed


def test_absolute_pattern_matches_absolute_path(tmp_path: Path) -> None:
    target = (tmp_path / "vault" / "key").as_posix()
    subject = policy(tmp_path, tmp_path.as_posix() + "/vault/*")

    assert reason(subject.check_args("view", {"path": target})) is (
        DenialReason.PROTECTED_PATH
    )


@pytest.mark.skipif(os.name != "nt", reason="case folding is Windows-only")
def test_windows_case_and_separators_match(tmp_path: Path) -> None:
    subject = policy(tmp_path, PROTECTED)

    decision = subject.check_args("view", {"path": "INVENTORIES\\Prod\\HOSTS.yml"})

    assert reason(decision) is DenialReason.PROTECTED_PATH


def test_json_string_arguments_are_parsed(tmp_path: Path) -> None:
    subject = policy(tmp_path, PROTECTED)

    assert not subject.check_args("view", '{"path": "inventories/a/hosts"}').allowed
    assert subject.check_args("view", None).allowed


def deep(levels: int) -> Any:  # noqa: ANN401
    value: Any = "x"
    for _ in range(levels):
        value = [value]
    return value


@pytest.mark.parametrize("args", ["not json", {1: "x"}, object(), deep(40)], ids=repr)
def test_unparseable_arguments_are_unevaluable(tmp_path: Path, args: object) -> None:
    assert reason(policy(tmp_path).check_args("view", args)) is (
        DenialReason.UNEVALUABLE
    )


class Sink:
    def __init__(self) -> None:
        self.entries: list[tuple[str, str, str | None]] = []

    async def emit_denial(self, tool: str, reason: str, pattern: str | None) -> None:
        self.entries.append((tool, reason, pattern))


async def test_reporter_logs_each_call_id_once() -> None:
    sink = Sink()
    reporter = DenialReporter(sink)
    protected = Decision(
        allowed=False, reason=DenialReason.PROTECTED_PATH, pattern=PROTECTED
    )
    outside = Decision(
        allowed=False,
        reason=DenialReason.OUTSIDE_WORKING_DIRECTORY,
        pattern="ignored",
    )

    await reporter.report("view", protected, "call-1")
    await reporter.report("read", protected, "call-1")
    await reporter.report("view", outside)
    await reporter.report("view", outside)

    assert sink.entries == [
        ("view", "protected_path", PROTECTED),
        ("view", "outside_working_directory", None),
        ("view", "outside_working_directory", None),
    ]
