# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

# ruff: noqa: T201, S101, PLR2004
"""Spike: prove the experimental Copilot SDK session fork works. Uses real tokens.

Kept for re-running after SDK or CLI upgrades.
"""

import asyncio
import contextlib
import sys
import tempfile
import time
from typing import Any

from copilot import CopilotClient, PermissionHandler
from copilot.generated.rpc import SessionsForkRequest

SEED = "Remember the code word PELICAN-42. Reply only OK."
SECOND = (
    "Remember a second code word, OTTER-7. Then reply with the first code word only."
)
LIST = "List every code word you have been given."


async def _ask(session: Any, prompt: str) -> str:  # noqa: ANN401
    event = await session.send_and_wait(prompt, timeout=120.0)
    return str(getattr(getattr(event, "data", None), "content", "") or "")


async def _resume(client: Any, session_id: str, cwd: str) -> Any:  # noqa: ANN401
    return await client.resume_session(
        session_id,
        on_permission_request=PermissionHandler.approve_all,
        working_directory=cwd,
    )


async def _fork(client: Any, session_id: str) -> tuple[str, float]:  # noqa: ANN401
    started = time.monotonic()
    result = await client.rpc.sessions.fork(SessionsForkRequest(session_id=session_id))
    return result.session_id, time.monotonic() - started


async def main() -> int:
    """Run the spike steps and print what was observed."""
    cwd = tempfile.mkdtemp(prefix="archon-copilot-fork-")
    client = CopilotClient()
    await client.start()
    sessions: list[Any] = []
    try:
        seed = await client.create_session(
            on_permission_request=PermissionHandler.approve_all, working_directory=cwd
        )
        sessions.append(seed)
        print("1 seed:", await _ask(seed, SEED))
        source_before = len(await seed.get_events())

        fork_a, took = await _fork(client, seed.session_id)
        assert fork_a != seed.session_id
        assert took < 5, took
        print(f"2 fork ok in {took:.2f}s")

        fa = await _resume(client, fork_a, cwd)
        sessions.append(fa)
        reply = await _ask(fa, SECOND)
        print("3 fork reply:", reply)
        assert "PELICAN-42" in reply

        listing = await _ask(seed, LIST)
        print("4 source listing:", listing)
        assert "PELICAN-42" in listing
        assert "OTTER-7" not in listing

        fork_g, _ = await _fork(client, seed.session_id)
        fg = await _resume(client, fork_g, cwd)
        sessions.append(fg)
        listing = await _ask(fg, LIST)
        print("5 second fork listing:", listing)
        assert "PELICAN-42" in listing
        assert "OTTER-7" not in listing

        # The source gained its own turn (step 4) plus whatever the forks added.
        events = await seed.get_events()
        print("6 source events:", source_before, "->", len(events))
        print("  types:", [str(e.type) for e in events[source_before:]])

        try:
            await _fork(client, "00000000-0000-0000-0000-000000000000")
        except Exception as error:  # noqa: BLE001
            print("7 unknown id:", type(error).__name__, vars(error))
    finally:
        for session in sessions:
            with contextlib.suppress(Exception):
                await session.disconnect()
        with contextlib.suppress(Exception):
            await client.stop()
    print("spike passed")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
