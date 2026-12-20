# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio
import time

from fakes import FakeClient, FakeSession, Harness, prompt_params, tool_start
from proc_helpers import pid_alive, start_runtime, stop_runtime

CANCEL_BUDGET_SECONDS = 2.0


async def test_cancel_kills_tool_processes_within_budget_and_keeps_runtime() -> None:
    runtime, child_pid = start_runtime()
    try:

        async def open_tool(session: FakeSession) -> None:
            session.emit(tool_start("sh"))

        harness = Harness(
            FakeSession(on_send=open_tool), FakeClient(runtime_pid=runtime.pid)
        )
        session_id = await harness.new_session()
        turn = asyncio.create_task(
            harness.call("session/prompt", prompt_params(session_id))
        )
        await asyncio.sleep(0.1)

        started = time.monotonic()
        await harness.cancel(session_id)
        while pid_alive(child_pid) and time.monotonic() - started < 5:  # noqa: ASYNC110
            await asyncio.sleep(0.05)
        elapsed = time.monotonic() - started
        response = await asyncio.wait_for(turn, CANCEL_BUDGET_SECONDS)

        assert not pid_alive(child_pid)
        assert elapsed < CANCEL_BUDGET_SECONDS
        assert runtime.poll() is None
        assert response["result"] == {"stopReason": "cancelled"}
        assert harness.client.force_stop_calls == 0
    finally:
        stop_runtime(runtime)
