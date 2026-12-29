# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Guards the experimental SDK session fork the provider relies on."""

import dataclasses
import inspect

from copilot.generated.rpc import (
    ServerSessionsApi,
    SessionsForkRequest,
    SessionsForkResult,
)


def test_sdk_still_exposes_the_fork_rpc() -> None:
    fields = {field.name for field in dataclasses.fields(SessionsForkRequest)}
    assert {"session_id", "to_event_id"} <= fields
    assert "session_id" in {f.name for f in dataclasses.fields(SessionsForkResult)}
    parameters = inspect.signature(ServerSessionsApi.fork).parameters
    assert "params" in parameters
