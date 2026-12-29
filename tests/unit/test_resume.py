# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio

import pytest
from copilot._jsonrpc import JsonRpcError

from fakes import (
    FakeClient,
    FakeSession,
    Harness,
    delta,
    error,
    idle,
    new_session_params,
    prompt_params,
)

NOT_FOUND_RESULT = {
    "type": "result",
    "text": "",
    "stopReason": "end_turn",
    "tokensUnknown": True,
    "sessionNotFound": True,
}


def known_harness(session: FakeSession | None = None) -> Harness:
    old = session or FakeSession("old-1")
    return Harness(client=FakeClient(known_sessions={old.session_id: old}))


async def test_known_id_resumes_with_current_request_options() -> None:
    harness = known_harness()

    session_id = await harness.new_session(
        cwd="/work",
        resumeSessionId="old-1",
        model="gpt-test",
        nodeConfig={"reasoningEffort": "high"},
        appendSystemPrompt="extra",
    )

    assert session_id == "old-1"
    assert harness.client.metadata_calls == ["old-1"]
    assert harness.client.create_calls == []
    (call,) = harness.client.resume_calls
    assert call["session_id"] == "old-1"
    assert call["working_directory"] == "/work"
    assert call["model"] == "gpt-test"
    assert call["reasoning_effort"] == "high"
    assert call["streaming"] is True
    assert call["system_message"] == {"mode": "append", "content": "extra"}
    assert callable(call["on_permission_request"])
    record = harness.dispatcher._sessions._registry.get("old-1")  # noqa: SLF001
    assert record.resumed is True


async def test_resumed_result_carries_session_id_and_resumed() -> None:
    harness = known_harness(FakeSession("old-1", script=[delta("hi"), idle()]))
    session_id = await harness.new_session(resumeSessionId="old-1")

    await harness.call("session/prompt", prompt_params(session_id))

    result = harness.writer.chunks()[-2]
    assert result["type"] == "result"
    assert result["sessionId"] == "old-1"
    assert result["resumed"] is True


async def test_fresh_result_omits_resumed_and_failed_result_keeps_session_id() -> None:
    harness = Harness(FakeSession(script=[error("boom"), idle()]))
    session_id = await harness.new_session()

    await harness.call("session/prompt", prompt_params(session_id))

    result = next(c for c in harness.writer.chunks() if c["type"] == "result")
    assert result["sessionId"] == session_id
    assert result["isError"] is True
    assert "resumed" not in result


async def test_resumed_turn_can_be_cancelled_and_resumed_again() -> None:
    started = asyncio.Event()

    async def hang(session: FakeSession) -> None:  # noqa: ARG001
        started.set()

    harness = known_harness(FakeSession("old-1", on_send=hang))
    session_id = await harness.new_session(resumeSessionId="old-1")
    turn = asyncio.create_task(
        harness.call("session/prompt", prompt_params(session_id))
    )
    await started.wait()

    await harness.cancel(session_id)
    response = await turn

    assert response["result"]["stopReason"] == "cancelled"
    assert await harness.new_session(resumeSessionId="old-1") == "old-1"
    assert len(harness.client.resume_calls) == 2


@pytest.mark.parametrize("resume_id", ["does-not-exist", "", "   "])
async def test_unknown_or_blank_id_becomes_a_stub(resume_id: str) -> None:
    harness = known_harness()

    session_id = await harness.new_session(resumeSessionId=resume_id)

    assert session_id not in {"old-1", resume_id}
    assert harness.client.resume_calls == []
    assert harness.client.create_calls == []
    assert harness.client.stop_calls == 1
    record = harness.dispatcher._sessions._registry.get(session_id)  # noqa: SLF001
    assert record.not_found is True
    assert record.session is None
    assert (harness.client.metadata_calls == []) == (not resume_id.strip())


async def test_json_rpc_error_from_metadata_is_not_found() -> None:
    harness = known_harness()
    harness.client.metadata_error = JsonRpcError(-32603, "misleading text")

    session_id = await harness.new_session(resumeSessionId="old-1")

    record = harness.dispatcher._sessions._registry.get(session_id)  # noqa: SLF001
    assert record.not_found is True


async def test_prompt_on_stub_yields_only_the_not_found_result() -> None:
    harness = known_harness()
    stub_id = await harness.new_session(resumeSessionId="nope")

    response = await harness.call("session/prompt", prompt_params(stub_id), 4)

    assert response["result"] == {"stopReason": "end_turn"}
    assert harness.writer.chunks() == [NOT_FOUND_RESULT]
    assert harness.client.model_calls == 0
    again = await harness.call("session/prompt", prompt_params(stub_id))
    assert again["error"]["code"] == -32602
    fresh = await harness.new_session()
    assert fresh == harness.client.session.session_id


@pytest.mark.parametrize(
    "failure",
    [
        ("metadata_error", TimeoutError("Session not found")),
        ("metadata_error", RuntimeError("Session not found: x")),
        ("resume_error", JsonRpcError(-32603, "Session not found: x")),
        ("resume_error", OSError("process exited")),
    ],
)
async def test_other_failures_are_create_errors_never_not_found(
    failure: tuple[str, BaseException],
) -> None:
    harness = known_harness()
    setattr(harness.client, *failure)

    response = await harness.call(
        "session/new",
        {
            "cwd": "/w",
            "mcpServers": [],
            "_meta": {
                "archon": {
                    "request": {"prompt": "x", "cwd": "/w", "resumeSessionId": "old-1"}
                }
            },
        },
    )

    assert response["error"] == {
        "code": -32603,
        "message": "Could not create the session",
    }
    assert harness.writer.chunks() == []
    assert harness.client.force_stop_calls == 1


def fork_harness() -> tuple[Harness, FakeSession, FakeSession]:
    source = FakeSession("src-1")
    copy = FakeSession("copy-1", script=[delta("hi"), idle()])
    client = FakeClient(known_sessions={"src-1": source}, fork_targets={"src-1": copy})
    return Harness(client=client), source, copy


async def test_fork_resumes_a_copy_and_reports_its_id() -> None:
    harness, source, copy = fork_harness()

    session_id = await harness.new_session(
        resumeSessionId="src-1", forkSession=True, model="gpt-test"
    )
    await harness.call("session/prompt", prompt_params(session_id))

    assert session_id == "copy-1"
    assert harness.client.fork_calls == ["src-1"]
    (call,) = harness.client.resume_calls
    assert call["session_id"] == "copy-1"
    assert call["model"] == "gpt-test"
    assert source.prompts == []
    assert len(copy.prompts) == 1
    result = next(c for c in harness.writer.chunks() if c["type"] == "result")
    assert result["sessionId"] == "copy-1"


async def test_fork_without_resume_id_creates_a_fresh_session() -> None:
    harness, _, _ = fork_harness()

    await harness.new_session(forkSession=True)

    assert harness.client.fork_calls == []
    assert len(harness.client.create_calls) == 1


async def test_fork_of_unknown_source_is_session_not_found() -> None:
    harness, _, _ = fork_harness()

    session_id = await harness.new_session(resumeSessionId="gone", forkSession=True)
    await harness.call("session/prompt", prompt_params(session_id))

    assert harness.client.fork_calls == []
    assert harness.writer.chunks()[0] == NOT_FOUND_RESULT


@pytest.mark.parametrize("failing", ["fork", "resume"])
async def test_failed_fork_never_falls_back(failing: str) -> None:
    harness, _, _ = fork_harness()
    boom = JsonRpcError(-32603, "boom")
    if failing == "fork":
        harness.client.fork_error = boom
    else:
        harness.client.resume_error = boom

    response = await harness.call(
        "session/new",
        new_session_params(resumeSessionId="src-1", forkSession=True),
    )

    assert response["error"]["message"] == "Could not create the session"
    assert harness.client.create_calls == []
    assert harness.client.resume_calls == []
    assert harness.client.force_stop_calls == 1
