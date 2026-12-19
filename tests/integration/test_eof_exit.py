# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import time

from conftest import SpawnProvider
from test_initialize import initialize_request


def test_exits_zero_within_two_seconds_of_eof(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()
    provider.send(initialize_request(1))
    provider.read_message()

    started = time.monotonic()
    provider.close_stdin()
    code = provider.process.wait(timeout=2)

    assert code == 0
    assert time.monotonic() - started < 2


def test_exits_zero_on_immediate_eof(spawn_provider: SpawnProvider) -> None:
    provider = spawn_provider()

    provider.close_stdin()

    assert provider.process.wait(timeout=2) == 0
