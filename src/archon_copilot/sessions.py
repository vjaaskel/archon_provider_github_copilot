# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Archon sessions, streaming turns and cancellation over Copilot sessions."""

import asyncio
import contextlib
import json
import time
import uuid
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from archon_copilot.contract_models import (
    OutputFormat,
    ProviderChunkNotification,
    ProviderEvent,
    ProviderNewSessionRequest,
    ProviderNewSessionResponse,
    ProviderPromptRequest,
    ProviderPromptResponse,
    ProviderSettled,
    ProviderStopReason,
    UserCredentials,
)
from archon_copilot.credentials import (
    CopilotClientFactory,
    CopilotClientLike,
    SessionLike,
    build_client,
    read_cli_path,
    read_config_list,
    read_config_str,
)
from archon_copilot.events import Chunk, Kind, event_kind
from archon_copilot.failures import stream_ended
from archon_copilot.logging import LogEmitter, LogEvent, LogLevel
from archon_copilot.permissions import (
    DenialReporter,
    PathPolicy,
    make_permission_handler,
    make_pre_tool_use_hook,
)
from archon_copilot.procs import runtime_pid, terminate_descendants
from archon_copilot.protected import ProtectedPatternError, ProtectedPatterns
from archon_copilot.structured import (
    ValidationOutcome,
    check_schema,
    validate_response,
)
from archon_copilot.turn import Turn, not_found_result
from archon_copilot.writer import MessageWriter

VENDOR = "github-copilot"
CANCEL_TIMEOUT_SECONDS = 1.5
STOP_TIMEOUT_SECONDS = 3.0
VALID_EFFORTS = frozenset({"low", "medium", "high", "xhigh"})

COALESCE_SECONDS = 0.25
_TEXT_KINDS = frozenset({"agent_message_chunk", "agent_thought_chunk"})

# Queued to wake a turn that is waiting for an event so it can notice a cancel.
_WAKE = object()


class UnknownSessionError(LookupError):
    """The session id is not one this provider created."""


class SessionBusyError(RuntimeError):
    """A prompt arrived while the session still had a turn running."""


class SessionCreateError(RuntimeError):
    """The Copilot session could not be created."""


class InvalidConfigError(ValueError):
    """The provider configuration in the request is not valid."""


def _protected_patterns(
    node: Mapping[str, Any] | None, assistant: Mapping[str, Any] | None
) -> ProtectedPatterns:
    try:
        return ProtectedPatterns.parse(
            read_config_list(node, assistant, "protectedPaths")
        )
    except (ProtectedPatternError, TypeError) as error:
        raise InvalidConfigError from error


@dataclass
class SessionRecord:
    """One Archon session and the single Copilot session behind it."""

    session_id: str
    client: CopilotClientLike
    session: SessionLike | None
    cwd: str
    model: str | None
    reasoning_effort: str | None
    active_turn: Turn | None = None
    resumed: bool = False
    not_found: bool = False
    output_schema: dict[str, Any] | None = None


class SessionRegistry:
    """In-memory sessions by id; unknown ids are protocol errors."""

    def __init__(self) -> None:
        self._records: dict[str, SessionRecord] = {}

    def add(self, record: SessionRecord) -> None:
        """Register ``record``."""
        self._records[record.session_id] = record

    def find(self, session_id: str) -> SessionRecord | None:
        """Return the record for ``session_id``, or None."""
        return self._records.get(session_id)

    def get(self, session_id: str) -> SessionRecord:
        """Return the record for ``session_id`` or raise ``UnknownSessionError``."""
        record = self._records.get(session_id)
        if record is None:
            raise UnknownSessionError
        return record

    def remove(self, session_id: str) -> None:
        """Forget ``session_id`` if it is registered."""
        self._records.pop(session_id, None)

    def all(self) -> list[SessionRecord]:
        """Return every registered record."""
        return list(self._records.values())


def _host_token(credentials: Iterable[Any] | None) -> str | None:
    for credential in credentials or []:
        if isinstance(credential, UserCredentials) and credential.vendor == VENDOR:
            return credential.key
    return None


def _system_text(system_prompt: str | list[str] | None, append: str | None) -> str:
    parts = [system_prompt] if isinstance(system_prompt, str) else system_prompt or []
    return "\n\n".join(part for part in (*parts, append) if part)


def _first(*values: str | None) -> str | None:
    return next((value for value in values if value), None)


def _output_schema(output_format: OutputFormat | None) -> dict[str, Any] | None:
    if output_format is None:
        return None
    dumped = output_format.model_dump(mode="json", by_alias=True)
    schema: dict[str, Any] = dumped["schema"]
    return schema


class _TextMerger:
    """Merge consecutive text chunks of one kind; other chunks pass straight through."""

    def __init__(self, emit: Callable[[ProviderEvent], Awaitable[None]]) -> None:
        self._emit = emit
        self._pending: tuple[str, str] | None = None

    @property
    def wait(self) -> float | None:
        """Seconds to wait for the next event before flushing, None when idle."""
        return COALESCE_SECONDS if self._pending is not None else None

    async def flush(self) -> None:
        """Emit the merged text, if any."""
        if self._pending is None:
            return
        kind, text = self._pending
        self._pending = None
        await self._emit(ProviderEvent.model_validate({"type": kind, "text": text}))

    async def add(self, chunk: ProviderEvent) -> None:
        """Merge a text chunk or flush and emit anything else."""
        body = chunk.model_dump(mode="json", by_alias=True)
        kind = body.get("type")
        if kind not in _TEXT_KINDS:
            await self.flush()
            await self._emit(chunk)
            return
        if self._pending is not None and self._pending[0] != kind:
            await self.flush()
        previous = self._pending[1] if self._pending else ""
        self._pending = (kind, previous + body["text"])


class SessionManager:
    """Create sessions, run and cancel turns, and stream chunks to the host."""

    def __init__(
        self,
        factory: CopilotClientFactory,
        writer: MessageWriter,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._factory = factory
        self._writer = writer
        self._clock = clock
        self._registry = SessionRegistry()
        self._log = LogEmitter(writer)

    async def create_session(
        self, request: ProviderNewSessionRequest
    ) -> ProviderNewSessionResponse:
        """Open a Copilot session for ``request``; never replaces the system message."""
        asked = request.field_meta.archon.request
        node, assistant = asked.nodeConfig, asked.assistantConfig
        model = _first(
            asked.model,
            read_config_str(node, "model"),
            read_config_str(assistant, "model"),
        )
        effort = _first(
            read_config_str(node, "reasoningEffort"),
            read_config_str(assistant, "reasoningEffort"),
        )
        if effort not in VALID_EFFORTS:
            effort = None
        system = _system_text(asked.systemPrompt, asked.appendSystemPrompt)
        policy = PathPolicy(request.cwd, _protected_patterns(node, assistant))
        reporter = DenialReporter(self._log)
        client = build_client(
            self._factory,
            read_cli_path(assistant),
            _host_token(asked.userCredentials),
            asked.env,
        )
        options: dict[str, Any] = {
            "working_directory": request.cwd,
            "model": model,
            "reasoning_effort": effort,
            "streaming": True,
            "system_message": {"mode": "append", "content": system} if system else None,
            "on_permission_request": make_permission_handler(policy, reporter),
            "hooks": {"on_pre_tool_use": make_pre_tool_use_hook(policy, reporter)},
            # No ambient Copilot configuration, instructions, skills or MCP servers.
            "enable_config_discovery": False,
            "skip_custom_instructions": True,
            "enable_skills": False,
            "enable_file_hooks": False,
            "enable_on_demand_instruction_discovery": False,
            "mcp_servers": {},
        }
        resume_id = asked.resumeSessionId
        session: SessionLike | None
        try:
            await client.start()
            if resume_id is None:
                session = await client.create_session(**options)
            elif asked.forkSession:
                session = await self._fork_and_resume(client, resume_id, options)
            else:
                session = await self._resume(client, resume_id, options)
        except Exception as error:
            with contextlib.suppress(Exception):
                await client.force_stop()
            raise SessionCreateError from error
        if session is None:
            return await self._register_stub(client, request.cwd, model, effort)
        self._registry.add(
            SessionRecord(
                session.session_id,
                client,
                session,
                request.cwd,
                model,
                effort,
                resumed=resume_id is not None,
                output_schema=_output_schema(asked.outputFormat),
            )
        )
        return ProviderNewSessionResponse(sessionId=session.session_id)

    async def _exists(self, client: CopilotClientLike, session_id: str) -> bool:
        """Return whether ``session_id`` exists, decided by type only."""
        # The SDK import is slow; defer it so the handshake starts quickly.
        from copilot._jsonrpc import JsonRpcError  # noqa: PLC0415

        if not session_id.strip():
            return False
        try:
            metadata = await client.get_session_metadata(session_id)
        except JsonRpcError:
            return False
        return metadata is not None

    async def _resume(
        self, client: CopilotClientLike, session_id: str, options: dict[str, Any]
    ) -> SessionLike | None:
        """Resume ``session_id``; None means it does not exist."""
        if not await self._exists(client, session_id):
            return None
        return await client.resume_session(session_id, **options)

    async def _fork_and_resume(
        self, client: CopilotClientLike, session_id: str, options: dict[str, Any]
    ) -> SessionLike | None:
        """Resume a copy of ``session_id``; None means the source does not exist.

        The source session is left unchanged. A failing fork or resume raises; it
        never falls back to a fresh session or to the source itself.
        """
        from copilot.generated.rpc import SessionsForkRequest  # noqa: PLC0415

        if not await self._exists(client, session_id):
            return None
        await self._log.emit(LogLevel.INFO, LogEvent.FORK_STARTED)
        forked = await client.rpc.sessions.fork(
            SessionsForkRequest(session_id=session_id)
        )
        await self._log.emit(LogLevel.INFO, LogEvent.FORK_COMPLETED)
        return await client.resume_session(forked.session_id, **options)

    async def _register_stub(
        self,
        client: CopilotClientLike,
        cwd: str,
        model: str | None,
        effort: str | None,
    ) -> ProviderNewSessionResponse:
        with contextlib.suppress(Exception):
            async with asyncio.timeout(STOP_TIMEOUT_SECONDS):
                await client.stop()
        stub_id = str(uuid.uuid4())
        self._registry.add(
            SessionRecord(stub_id, client, None, cwd, model, effort, not_found=True)
        )
        return ProviderNewSessionResponse(sessionId=stub_id)

    async def run_turn(self, request: ProviderPromptRequest) -> ProviderPromptResponse:
        """Run one prompt to its result; returns how the turn stopped."""
        record = self._registry.get(request.sessionId)
        if record.active_turn is not None:
            raise SessionBusyError
        if record.session is None:
            self._registry.remove(record.session_id)
            await self._emit(record.session_id, not_found_result())
            return ProviderPromptResponse(stopReason=ProviderStopReason.end_turn)
        turn = Turn(record.session_id, resumed=record.resumed)
        record.active_turn = turn
        loop = asyncio.get_running_loop()

        def on_event(event: Any) -> None:  # noqa: ANN401
            with contextlib.suppress(RuntimeError):  # loop already closed
                loop.call_soon_threadsafe(turn.inbox.put_nowait, event)

        session = record.session
        unsubscribe = session.on(on_event)
        try:
            await self._drive(
                session, turn, request.prompt[0].text, record.output_schema
            )
        finally:
            unsubscribe()
            turn.done = True
            record.active_turn = None
            turn.finished.set()
        return ProviderPromptResponse(stopReason=turn.stop_reason)

    async def cancel_turn(self, session_id: str) -> None:
        """Cancel the running turn of ``session_id``; a no-op when there is none."""
        record = self._registry.find(session_id)
        turn = record.active_turn if record else None
        if record is None or turn is None or turn.done or turn.cancelled:
            return
        turn.cancelled = True
        turn.inbox.put_nowait(_WAKE)
        await asyncio.gather(self._abort(record), self._stop_descendants(record))

    async def shutdown(self) -> None:
        """Cancel running turns, wait for them to end, then stop every runtime."""
        records = self._registry.all()
        for record in records:
            turn = record.active_turn
            await self.cancel_turn(record.session_id)
            if turn is not None:
                with contextlib.suppress(TimeoutError):
                    async with asyncio.timeout(STOP_TIMEOUT_SECONDS):
                        await turn.finished.wait()
        for record in records:
            self._registry.remove(record.session_id)
            with contextlib.suppress(Exception):
                async with asyncio.timeout(STOP_TIMEOUT_SECONDS):
                    await record.client.stop()

    async def _drive(
        self,
        session: SessionLike,
        turn: Turn,
        prompt: str,
        schema: dict[str, Any] | None,
    ) -> None:
        outcome: ValidationOutcome | None = None
        if schema is not None:
            outcome = check_schema(schema)
        if schema is None or (outcome is not None and outcome.ok):
            # An unusable schema never reaches Copilot.
            outcome = None
            await self._send_and_consume(session, turn, prompt, schema)
            if schema is not None and not turn.cancelled and turn.failure is None:
                outcome = await asyncio.to_thread(
                    validate_response, "".join(turn.text_parts), schema
                )
        if turn.cancelled:
            status = "cancelled"
        elif turn.errored:
            status = "failed"
        else:
            status = "completed"
        await self._emit_all(turn.session_id, turn.close_open_tools(status))
        await self._emit(turn.session_id, turn.build_result(outcome))
        if turn.should_settle(self._clock()):
            await self._emit(turn.session_id, ProviderSettled(type="settled"))

    async def _send_and_consume(
        self,
        session: SessionLike,
        turn: Turn,
        prompt: str,
        schema: dict[str, Any] | None,
    ) -> None:
        try:
            await session.send(prompt, response_schema=schema)
        except Exception:  # noqa: BLE001
            if not turn.cancelled and turn.failure is None:
                turn.failure = stream_ended()
        else:
            await self._consume(turn)

    async def _consume(self, turn: Turn) -> None:
        # Token-sized deltas are merged into one chunk per short window; hosts
        # such as `archon chat` render and cap each chunk separately.
        merger = _TextMerger(lambda chunk: self._emit(turn.session_id, chunk))
        try:
            while not turn.cancelled:
                try:
                    async with asyncio.timeout(merger.wait):
                        event = await turn.inbox.get()
                except TimeoutError:
                    await merger.flush()
                    continue
                if event is _WAKE:
                    continue
                if event_kind(event) is Kind.IDLE:
                    return
                for chunk in turn.process(event, self._clock()):
                    await merger.add(chunk)
                if turn.errored:
                    return
        finally:
            await merger.flush()

    async def _abort(self, record: SessionRecord) -> None:
        if record.session is None:
            return
        with contextlib.suppress(Exception):
            async with asyncio.timeout(CANCEL_TIMEOUT_SECONDS):
                await record.session.abort()

    async def _stop_descendants(self, record: SessionRecord) -> None:
        pid = runtime_pid(record.client)
        with contextlib.suppress(Exception):
            if pid is not None:
                await asyncio.to_thread(terminate_descendants, pid)
                return
            # Without a runtime pid the tool processes cannot be found, so the
            # runtime itself is stopped and the session is no longer usable.
            self._registry.remove(record.session_id)
            await record.client.force_stop()

    async def _emit_all(self, session_id: str, chunks: Iterable[ProviderEvent]) -> None:
        for chunk in chunks:
            await self._emit(session_id, chunk)

    async def _emit(self, session_id: str, chunk: Chunk) -> None:
        body = chunk.model_dump(mode="json", by_alias=True, exclude_none=True)
        # Validates the notification against the contract before it is sent.
        ProviderChunkNotification.model_validate(
            {"sessionId": session_id, "chunk": body}
        )
        message = {
            "jsonrpc": "2.0",
            "method": "_archon/chunk",
            "params": {"sessionId": session_id, "chunk": body},
        }
        await self._writer.write(json.dumps(message).encode("utf-8"))
