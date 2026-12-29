# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import asyncio
import json
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from copilot._jsonrpc import JsonRpcError

from archon_copilot.dispatch import Dispatcher
from archon_copilot.framing import Message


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
class FakeEvent:
    """A recorded SDK session event: ``type`` is the event type string.

    Attribute names below were read from the pinned SDK (1.0.35,
    ``copilot/generated/session_events.py``):
    - ``assistant.message_delta`` / ``assistant.reasoning_delta``: ``delta_content``
    - ``tool.execution_start``: ``tool_call_id``, ``tool_name``
    - ``tool.execution_progress``: ``tool_call_id``, ``progress_message``
    - ``tool.execution_partial_result``: ``tool_call_id``, ``partial_output``
    - ``tool.execution_complete``: ``tool_call_id``, ``success``, ``result.content``
    - ``subagent.*``: ``tool_call_id``, ``agent_name``, ``agent_description``
    - ``session.warning``: ``warning_type``, ``message``; ``session.error``:
      ``error_type``, ``message``; ``session.idle`` has no fields.
    The runtime pid is the private ``CopilotClient._cli_process.pid``.
    """

    type: str
    data: Any = field(default_factory=SimpleNamespace)


def event(kind: str, **data: Any) -> FakeEvent:  # noqa: ANN401
    return FakeEvent(kind, SimpleNamespace(**data))


def delta(text: str) -> FakeEvent:
    return event("assistant.message_delta", delta_content=text)


def thought(text: str) -> FakeEvent:
    return event("assistant.reasoning_delta", delta_content=text)


def tool_start(call_id: str, name: str = "bash") -> FakeEvent:
    return event("tool.execution_start", tool_call_id=call_id, tool_name=name)


def tool_progress(call_id: str) -> FakeEvent:
    return event("tool.execution_progress", tool_call_id=call_id, progress_message="x")


def tool_output(call_id: str) -> FakeEvent:
    return event(
        "tool.execution_partial_result", tool_call_id=call_id, partial_output="x"
    )


def tool_complete(
    call_id: str, *, success: bool = True, content: str = ""
) -> FakeEvent:
    result = SimpleNamespace(content=content) if content else None
    return event(
        "tool.execution_complete", tool_call_id=call_id, success=success, result=result
    )


def idle() -> FakeEvent:
    return event("session.idle")


def error(
    message: str = "boom",
    *,
    error_type: str = "query",
    error_code: str | None = None,
    status_code: int | None = None,
    retry_after_ms: Any = None,  # noqa: ANN401
) -> FakeEvent:
    data: dict[str, Any] = {
        "error_type": error_type,
        "error_code": error_code,
        "status_code": status_code,
        "message": message,
    }
    if retry_after_ms is not None:
        data["retry_after_ms"] = retry_after_ms
    return event("session.error", **data)


def usage(  # noqa: PLR0913
    input_tokens: Any = None,  # noqa: ANN401
    output_tokens: Any = None,  # noqa: ANN401
    *,
    reasoning_tokens: Any = None,  # noqa: ANN401
    cache_read_tokens: Any = None,  # noqa: ANN401
    cache_write_tokens: Any = None,  # noqa: ANN401
    model: str = "gpt-test",
    api_call_id: str | None = None,
    cost: float | None = 1.5,
) -> FakeEvent:
    return event(
        "assistant.usage",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        reasoning_tokens=reasoning_tokens,
        cache_read_tokens=cache_read_tokens,
        cache_write_tokens=cache_write_tokens,
        model=model,
        api_call_id=api_call_id,
        cost=cost,
    )


@dataclass
class FakeSession:
    """Scripted stand-in for the SDK session: replays events when ``send`` runs."""

    session_id: str = "copilot-session-1"
    script: list[FakeEvent] = field(default_factory=lambda: [delta("hi"), idle()])
    on_send: Callable[["FakeSession"], Awaitable[None]] | None = None
    send_error: BaseException | None = None
    prompts: list[str] = field(default_factory=list)
    response_schemas: list[dict[str, Any] | None] = field(default_factory=list)
    abort_calls: int = 0
    handlers: list[Callable[[Any], None]] = field(default_factory=list)

    @property
    def send_count(self) -> int:
        return len(self.prompts)

    def on(self, handler: Callable[[Any], None]) -> Callable[[], None]:
        self.handlers.append(handler)
        return lambda: (
            self.handlers.remove(handler) if handler in self.handlers else None
        )

    def emit(self, *events: FakeEvent) -> None:
        for item in events:
            for handler in list(self.handlers):
                handler(item)

    async def send(
        self, prompt: str, *, response_schema: dict[str, Any] | None = None
    ) -> str:
        self.prompts.append(prompt)
        self.response_schemas.append(response_schema)
        if self.send_error is not None:
            raise self.send_error
        if self.on_send is not None:
            await self.on_send(self)
        else:
            self.emit(*self.script)
        return "message-id"

    async def abort(self) -> None:
        self.abort_calls += 1

    async def disconnect(self) -> None:
        return None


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
    force_stop_calls: int = 0
    session: FakeSession = field(default_factory=FakeSession)
    create_error: BaseException | None = None
    create_calls: list[dict[str, Any]] = field(default_factory=list)
    runtime_pid: int | None = None
    known_sessions: dict[str, FakeSession] = field(default_factory=dict)
    resume_calls: list[dict[str, Any]] = field(default_factory=list)
    resume_error: BaseException | None = None
    metadata_error: BaseException | None = None
    metadata_calls: list[str] = field(default_factory=list)
    fork_calls: list[str] = field(default_factory=list)
    fork_error: BaseException | None = None
    fork_targets: dict[str, FakeSession] = field(default_factory=dict)

    @property
    def rpc(self) -> SimpleNamespace:
        return SimpleNamespace(sessions=SimpleNamespace(fork=self._fork))

    async def _fork(self, params: Any) -> SimpleNamespace:  # noqa: ANN401
        if self.fork_error is not None:
            raise self.fork_error
        self.fork_calls.append(params.session_id)
        copy = self.fork_targets[params.session_id]
        self.known_sessions[copy.session_id] = copy
        return SimpleNamespace(session_id=copy.session_id)

    @property
    def _cli_process(self) -> SimpleNamespace | None:
        return (
            None if self.runtime_pid is None else SimpleNamespace(pid=self.runtime_pid)
        )

    async def start(self) -> None:
        if self.hang_on_start:
            await asyncio.sleep(3600)
        if self.start_error is not None:
            raise self.start_error

    async def stop(self) -> None:
        self.stop_calls += 1

    async def force_stop(self) -> None:
        self.force_stop_calls += 1

    async def create_session(self, **options: Any) -> FakeSession:  # noqa: ANN401
        if self.create_error is not None:
            raise self.create_error
        self.create_calls.append(dict(options))
        return self.session

    async def resume_session(self, session_id: str, **options: Any) -> FakeSession:  # noqa: ANN401
        if self.resume_error is not None:
            raise self.resume_error
        self.resume_calls.append({"session_id": session_id, **options})
        return self.known_sessions[session_id]

    async def get_session_metadata(self, session_id: str) -> Any | None:  # noqa: ANN401
        self.metadata_calls.append(session_id)
        if self.metadata_error is not None:
            raise self.metadata_error
        if not session_id.strip():
            raise JsonRpcError(-32603, "Invalid sessionId")
        if session_id not in self.known_sessions:
            return None
        return SimpleNamespace(session_id=session_id)

    @property
    def model_calls(self) -> int:
        sessions = [self.session, *self.known_sessions.values()]
        return sum(len(session.prompts) for session in sessions)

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


class RecordingWriter:
    """Collects every message the provider writes."""

    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []

    async def write(self, message: bytes) -> None:
        self.messages.append(json.loads(message))

    def chunks(self) -> list[dict[str, Any]]:
        return [
            m["params"]["chunk"]
            for m in self.messages
            if m["method"] == "_archon/chunk"
        ]

    def chunk_types(self) -> list[str]:
        return [chunk["type"] for chunk in self.chunks()]

    def denials(self) -> list[dict[str, Any]]:
        return [
            m["params"]
            for m in self.messages
            if m["method"] == "_archon/log"
            and m["params"]["bindings"]["event"] == "tool_denied"
        ]


def new_session_params(cwd: str = "/work", **request: Any) -> dict[str, Any]:  # noqa: ANN401
    return {
        "cwd": cwd,
        "mcpServers": [],
        "_meta": {"archon": {"request": {"prompt": "unused", "cwd": cwd, **request}}},
    }


def prompt_params(session_id: str, text: str = "do it") -> dict[str, Any]:
    return {"sessionId": session_id, "prompt": [{"type": "text", "text": text}]}


class SilentLog:
    async def emit(self, level: Any, event: Any) -> None:  # noqa: ANN401, ARG002
        return None


class Harness:
    """A dispatcher wired to a fake client and a recording writer."""

    def __init__(
        self,
        session: FakeSession | None = None,
        client: FakeClient | None = None,
        clock: Callable[[], float] = lambda: 0.0,
    ) -> None:
        self.client = client or FakeClient()
        if session is not None:
            self.client.session = session
        self.factory = FakeFactory(self.client)
        self.writer = RecordingWriter()
        self.dispatcher = Dispatcher(SilentLog(), self.factory, self.writer, clock)

    async def call(
        self,
        method: str,
        params: Any,  # noqa: ANN401
        request_id: int = 1,
    ) -> dict[str, Any]:
        frame = Message(
            json.dumps(
                {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
            ).encode()
        )
        response = await self.dispatcher.handle(frame)
        assert response is not None
        decoded: dict[str, Any] = json.loads(response)
        return decoded

    async def cancel(self, session_id: str) -> None:
        frame = Message(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "session/cancel",
                    "params": {"sessionId": session_id},
                }
            ).encode()
        )
        assert await self.dispatcher.handle(frame) is None

    async def new_session(self, **request: Any) -> str:  # noqa: ANN401
        response = await self.call("session/new", new_session_params(**request))
        session_id: str = response["result"]["sessionId"]
        return session_id

    def options(self) -> dict[str, Any]:
        """The options of the most recent create or resume call."""
        calls = self.client.resume_calls or self.client.create_calls
        return calls[-1]

    async def ask_permission(self, **request: Any) -> str:  # noqa: ANN401
        """Run the recorded permission handler; return the decision kind."""
        decision = await self.options()["on_permission_request"](
            SimpleNamespace(**request), {}
        )
        return str(decision.kind)

    async def pre_tool_use(
        self,
        tool: str,
        args: Any,  # noqa: ANN401
        call_id: str | None = None,
    ) -> dict[str, str] | None:
        """Run the recorded pre-tool-use hook."""
        hook_input: dict[str, Any] = {"toolName": tool, "toolArgs": args}
        if call_id is not None:
            hook_input["toolCallId"] = call_id
        result: dict[str, str] | None = await self.options()["hooks"][
            "on_pre_tool_use"
        ](hook_input, {})
        return result
