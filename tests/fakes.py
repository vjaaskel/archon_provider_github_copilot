# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass
class FakePolicy:
    state: str = "enabled"


@dataclass
class FakeModel:
    id: str = "gpt-test"
    name: str = "GPT Test"
    policy: FakePolicy | None = field(default_factory=FakePolicy)
    supported_reasoning_efforts: Sequence[str] | None = None


@dataclass
class FakeAuthStatus:
    isAuthenticated: bool = True  # noqa: N815


@dataclass
class FakeClient:
    """Configurable stand-in for the SDK client."""

    is_authenticated: bool = True
    models: list[FakeModel] = field(default_factory=lambda: [FakeModel()])
    start_error: BaseException | None = None
    auth_error: BaseException | None = None
    models_error: BaseException | None = None
    hang_on_start: bool = False
    stop_calls: int = 0

    async def start(self) -> None:
        if self.hang_on_start:
            await asyncio.sleep(3600)
        if self.start_error is not None:
            raise self.start_error

    async def stop(self) -> None:
        self.stop_calls += 1

    async def get_auth_status(self) -> FakeAuthStatus:
        if self.auth_error is not None:
            raise self.auth_error
        return FakeAuthStatus(self.is_authenticated)

    async def list_models(self) -> list[FakeModel]:
        if self.models_error is not None:
            raise self.models_error
        return list(self.models)


@dataclass
class FakeFactory:
    """Client factory that records constructor keyword arguments."""

    client: FakeClient = field(default_factory=FakeClient)
    create_error: BaseException | None = None
    calls: list[dict[str, Any]] = field(default_factory=list)

    def __call__(self, *args: Any, **kwargs: Any) -> FakeClient:  # noqa: ANN401, ARG002
        self.calls.append(kwargs)
        if self.create_error is not None:
            raise self.create_error
        return self.client
