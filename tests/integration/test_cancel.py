# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio

import pytest

from fakes import (
    FakeClient,
    FakeSession,
    Harness,
    delta,
    idle,
    prompt_params,
    tool_start,
)

FAKE_RUNTIME_PID = 4242


@pytest.fixture(autouse=True)
def terminated(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    pids: list[int] = []

    def record(pid: int) -> int:
        pids.append(pid)
        return 0

    monkeypatch.setattr("archon_copilot.sessions.terminate_descendants", record)
    return pids


async def start_turn(
    harness: Harness, session_id: str
) -> "asyncio.Task[dict[str, object]]":
    task: asyncio.Task[dict[str, object]] = asyncio.create_task(
        harness.call("session/prompt", prompt_params(session_id), 7)
    )
    await asyncio.sleep(0.05)
    return task


def running_harness() -> Harness:
    async def open_two_tools(session: FakeSession) -> None:
        session.emit(tool_start("a"), tool_start("b"))

    session = FakeSession(on_send=open_two_tools)
    return Harness(session, FakeClient(runtime_pid=FAKE_RUNTIME_PID))


async def test_cancel_aborts_closes_tools_and_never_settles(
    terminated: list[int],
) -> None:
    harness = running_harness()
    session_id = await harness.new_session()
    turn = await start_turn(harness, session_id)

    await harness.cancel(session_id)
    response = await asyncio.wait_for(turn, 2)

    assert response["result"] == {"stopReason": "cancelled"}
    assert harness.client.session.abort_calls == 1
    assert terminated == [FAKE_RUNTIME_PID]
    chunks = harness.writer.chunks()
    updates = [c for c in chunks if c["type"] == "tool_call_update"]
    assert sorted((u["toolCallId"], u["status"]) for u in updates) == [
        ("a", "cancelled"),
        ("b", "cancelled"),
    ]
    assert chunks[-1]["type"] == "result"
    assert chunks[-1]["stopReason"] == "cancelled"
    assert "settled" not in harness.writer.chunk_types()


async def test_events_after_cancel_are_not_streamed() -> None:
    harness = running_harness()
    session_id = await harness.new_session()
    turn = await start_turn(harness, session_id)

    await harness.cancel(session_id)
    harness.client.session.emit(delta("late"), idle())
    await asyncio.wait_for(turn, 2)

    assert "agent_message_chunk" not in harness.writer.chunk_types()


async def test_cancel_twice_or_with_no_turn_is_a_noop() -> None:
    harness = running_harness()
    session_id = await harness.new_session()

    await harness.cancel(session_id)
    turn = await start_turn(harness, session_id)
    await harness.cancel(session_id)
    await harness.cancel(session_id)
    await asyncio.wait_for(turn, 2)
    await harness.cancel(session_id)

    assert harness.client.session.abort_calls == 1
    assert harness.writer.chunk_types().count("result") == 1
    updates = [c for c in harness.writer.chunks() if c["type"] == "tool_call_update"]
    assert len(updates) == 2


async def test_cancel_after_idle_keeps_the_result() -> None:
    harness = Harness(FakeSession(), FakeClient(runtime_pid=FAKE_RUNTIME_PID))
    session_id = await harness.new_session()
    await harness.call("session/prompt", prompt_params(session_id))
    before = list(harness.writer.messages)

    await harness.cancel(session_id)

    assert harness.writer.messages == before
    assert harness.client.session.abort_calls == 0


async def test_cancel_for_unknown_session_is_ignored() -> None:
    harness = Harness()

    await harness.cancel("nope")

    assert harness.writer.messages == []


async def test_without_a_runtime_pid_the_runtime_is_force_stopped() -> None:
    async def open_tool(session: FakeSession) -> None:
        session.emit(tool_start("a"))

    harness = Harness(FakeSession(on_send=open_tool))
    session_id = await harness.new_session()
    turn = await start_turn(harness, session_id)

    await harness.cancel(session_id)
    await asyncio.wait_for(turn, 2)

    assert harness.client.force_stop_calls == 1
    after = await harness.call("session/prompt", prompt_params(session_id), 8)
    assert after["error"]["code"] == -32602


async def test_shutdown_cancels_running_turns_and_stops_runtimes() -> None:
    harness = running_harness()
    session_id = await harness.new_session()
    turn = await start_turn(harness, session_id)

    await harness.dispatcher.shutdown()
    response = await asyncio.wait_for(turn, 2)

    assert response["result"] == {"stopReason": "cancelled"}
    assert harness.client.stop_calls == 1
