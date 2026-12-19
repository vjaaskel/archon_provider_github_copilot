# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio
import json
import logging
import os
from typing import Any

import pytest

from archon_copilot.dispatch import Dispatcher
from archon_copilot.framing import Message
from archon_copilot.logging import LogEvent, LogLevel
from fakes import FakeClient, FakeFactory

SENTINEL = "SENTINEL-TOKEN-0123456789"


class RecordingLog:
    def __init__(self) -> None:
        self.entries: list[tuple[LogLevel, LogEvent]] = []

    async def emit(self, level: LogLevel, event: LogEvent) -> None:
        self.entries.append((level, event))


async def call(factory: FakeFactory, method: str, params: dict[str, Any]) -> str:
    frame = Message(
        json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode()
    )
    response = await Dispatcher(RecordingLog(), factory).handle(frame)
    assert response is not None
    return response.decode()


CREDENTIAL = {"vendor": "github-copilot", "kind": "api_key", "key": SENTINEL}


@pytest.mark.parametrize(
    "client",
    [
        FakeClient(),
        FakeClient(is_authenticated=False),
        FakeClient(models_error=RuntimeError(f"failed with {SENTINEL}")),
        FakeClient(start_error=OSError(f"cannot start {SENTINEL}")),
    ],
)
async def test_list_models_never_leaks_token(
    client: FakeClient,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    factory = FakeFactory(client)

    response = await call(
        factory,
        "_archon/list_models",
        {"scope": "user", "userCredentials": [CREDENTIAL]},
    )

    captured = capsys.readouterr()
    assert factory.calls[0]["github_token"] == SENTINEL
    assert SENTINEL not in response
    assert SENTINEL not in captured.out
    assert SENTINEL not in captured.err
    assert SENTINEL not in caplog.text
    assert SENTINEL not in "".join(os.environ.values())


async def test_check_credential_error_text_never_reaches_response() -> None:
    client = FakeClient(auth_error=RuntimeError(f"failed with {SENTINEL}"))

    response = await call(FakeFactory(client), "_archon/check_credential", {})

    assert SENTINEL not in response
    assert json.loads(response)["result"]["state"] == "check_failed"


async def test_token_not_retained_between_requests() -> None:
    factory = FakeFactory()

    await call(
        factory,
        "_archon/list_models",
        {"scope": "user", "userCredentials": [CREDENTIAL]},
    )
    await call(factory, "_archon/list_models", {"scope": "user"})

    assert "github_token" not in factory.calls[1]


async def test_concurrent_requests_do_not_share_token() -> None:
    factory = FakeFactory()

    await asyncio.gather(
        call(
            factory,
            "_archon/list_models",
            {"scope": "user", "userCredentials": [CREDENTIAL]},
        ),
        call(factory, "_archon/list_models", {"scope": "user"}),
    )

    tokens = [call_args.get("github_token") for call_args in factory.calls]
    assert sorted(tokens, key=str) == sorted([SENTINEL, None], key=str)
