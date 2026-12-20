# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from pathlib import Path
from typing import Any

import pytest

from fakes import (
    FakeClient,
    FakeSession,
    Harness,
    delta,
    idle,
    prompt_params,
    tool_complete,
    tool_start,
)
from schema_helpers import load_schema

PROTECTED = "inventories/**/hosts*"


def with_protected(*patterns: str) -> dict[str, Any]:
    return {"nodeConfig": {"protectedPaths": list(patterns)}}


async def test_inside_allowed_outside_refused_and_turn_completes(
    tmp_path: Path,
) -> None:
    script = [
        tool_start("a"),
        tool_complete("a"),
        tool_start("b"),
        tool_complete("b", success=False),
        delta("done"),
        idle(),
    ]
    harness = Harness(FakeSession(script=script))
    session_id = await harness.new_session(cwd=str(tmp_path))
    work = str(tmp_path)

    assert await harness.pre_tool_use("view", {"path": f"{work}\\a.txt"}) is None
    refusal = await harness.pre_tool_use(
        "view", {"path": str(tmp_path.parent / "x")}, "b"
    )
    answer = await harness.call("session/prompt", prompt_params(session_id))

    assert refusal is not None
    assert refusal["permissionDecision"] == "deny"
    assert answer["result"]["stopReason"] == "end_turn"
    assert "result" in harness.writer.chunk_types()


async def test_protected_paths_from_node_config_deny_through_both_hooks(
    tmp_path: Path,
) -> None:
    harness = Harness()
    await harness.new_session(cwd=str(tmp_path), **with_protected(PROTECTED))

    permission = await harness.ask_permission(
        kind="read", path="inventories/prod/hosts.yml"
    )
    hook = await harness.pre_tool_use("bash", {"command": "cat inventories/p/hosts"})
    fine = await harness.ask_permission(kind="read", path="inventories/prod/vars.yml")

    assert (permission, fine) == ("reject", "approve-once")
    assert hook is not None
    assert hook["permissionDecision"] == "deny"


async def test_assistant_config_is_used_when_node_config_omits_it(
    tmp_path: Path,
) -> None:
    harness = Harness()
    await harness.new_session(
        cwd=str(tmp_path), assistantConfig={"protectedPaths": [PROTECTED]}
    )

    assert await harness.pre_tool_use("view", {"path": "inventories/a/hosts"})


@pytest.mark.parametrize("bad", [[""], [3], ["a[b"], "not-a-list"])
async def test_invalid_patterns_fail_before_any_client_starts(
    tmp_path: Path, bad: object
) -> None:
    harness = Harness()

    response = await harness.call(
        "session/new",
        {
            "cwd": str(tmp_path),
            "mcpServers": [],
            "_meta": {
                "archon": {
                    "request": {
                        "prompt": "x",
                        "cwd": str(tmp_path),
                        "nodeConfig": {"protectedPaths": bad},
                    }
                }
            },
        },
    )

    assert response["error"]["code"] == -32602
    assert harness.factory.calls == []


async def test_each_denial_is_logged_once_with_no_secrets(tmp_path: Path) -> None:
    harness = Harness()
    await harness.new_session(cwd=str(tmp_path), **with_protected(PROTECTED))
    outside = str(tmp_path.parent / "secret-name")

    await harness.pre_tool_use("view", {"path": outside}, "c1")
    await harness.ask_permission(kind="read", path=outside, tool_call_id="c1")
    await harness.pre_tool_use("bash", {"command": "cat inventories/x/hosts"}, "c2")
    await harness.pre_tool_use("bash", "not json", "c3")

    entries = harness.writer.denials()
    assert [e["bindings"]["reason"] for e in entries] == [
        "outside_working_directory",
        "protected_path",
        "unevaluable",
    ]
    assert entries[1]["bindings"]["pattern"] == PROTECTED
    for entry in entries:
        load_schema("ProviderLogNotification").validate(entry)
    dumped = str(harness.writer.messages)
    assert "secret-name" not in dumped
    assert "inventories/x/hosts" not in dumped


@pytest.mark.parametrize("resume", [False, True])
async def test_ambient_configuration_is_off(tmp_path: Path, *, resume: bool) -> None:
    client = FakeClient()
    client.known_sessions["old"] = FakeSession(session_id="old")
    harness = Harness(client=client)

    await harness.new_session(
        cwd=str(tmp_path), **({"resumeSessionId": "old"} if resume else {})
    )

    options = harness.options()
    assert options["enable_config_discovery"] is False
    assert options["skip_custom_instructions"] is True
    assert options["enable_skills"] is False
    assert options["enable_file_hooks"] is False
    assert options["enable_on_demand_instruction_discovery"] is False
    assert options["mcp_servers"] == {}
    assert "skill_directories" not in options
    assert options["working_directory"] == str(tmp_path)
