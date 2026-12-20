# Research: Sessions, Streaming Turns and Cancellation

All clarifications resolved; SDK names verified against `github-copilot-sdk` 1.0.35
(`copilot/client.py`, `copilot/session.py`, `copilot/generated/session_events.py`).

## R1 Session creation

- **Decision**: One `CopilotClient` per Archon session (client `env` is client-level, not
  session-level), then `create_session(working_directory=cwd, model=..., reasoning_effort=...,
  streaming=True, system_message={"mode": "append", "content": appendSystemPrompt},
  on_permission_request=handler)`. System text comes from the request's `appendSystemPrompt` (and
  `systemPrompt` string forms are appended too, never `replace`).
- **Rationale**: `replace` drops SDK guardrails (spec FR-002); env isolation per session.
- **Alternatives**: shared client (cannot vary `env`); `replace` mode (rejected).

## R2 Event mapping (SDK event type → Archon chunk)

| SDK event | Chunk |
| --- | --- |
| `assistant.message_delta` | `agent_message_chunk` (text accumulates for the result) |
| `assistant.reasoning_delta` | `agent_thought_chunk` |
| `tool.execution_start` | `tool_call` |
| `tool.execution_progress`, `tool.execution_partial_result` | `tool_call_update`-progress is not terminal in the schema, so emit `heartbeat` and record activity; shell output refreshes the call's last-output time |
| `tool.execution_complete` | one terminal `tool_call_update` (`completed`/`failed`) |
| `subagent.started` / `completed` / `failed` | `subtask` (`started` / `completed` / `failed`) |
| `session.compaction_start` / `complete` | `compaction` (`started` / `completed`) |
| `session.warning` | `warning` |
| `session.error` | marks the turn as error |
| `session.idle` | ends the turn |
| anything else | ignored |

- **Decision**: Pure function per event returns zero or more chunks; the turn state owns
  ordering, de-duplication and bookkeeping.
- **Rationale**: Testable by replay; ordering preserved by a single in-order event queue.
- **Open item**: exact payload attribute names (`tool_call_id`, `delta_content`, …) are read from
  the generated dataclasses in tests-first mapper work; `tool_call_update` has no non-terminal
  status in the pinned schema (`completed|failed|cancelled`), so progress is a heartbeat.

## R3 Turn lifecycle

- **Decision**: `session.send(prompt)` then await an `asyncio.Event` set by `session.idle` or
  `session.error`; handler registered via `session.on` pushes events to an `asyncio.Queue`
  consumed in order by the turn task. On idle: close open tool calls (`failed` if the turn errored,
  else `completed`), emit exactly one `result`, then `settled` only if no tool call has had shell
  output within the activity window (default 5 s) and the turn was not cancelled.
- **Rationale**: Matches Claude/Codex stream handling and removed bundled provider; FR-007/008.
- **Alternatives**: `send_and_wait` (hides intermediate events and timeout semantics).

## R4 Cancellation

- **Decision**: `session/cancel` sets a cancelled flag, calls `session.abort()`, cancels the turn
  task, closes open tool calls once as `cancelled`, emits the `result` with
  `stopReason: cancelled` response, no `settled`. Descendant processes: snapshot the runtime
  process tree (`psutil`-free: `os.kill` process group on POSIX via `start_new_session`; on
  Windows `taskkill /T /F` on the runtime PID) and terminate it; the client is stopped
  (`force_stop`) as the fallback.
- **Rationale**: `abort()` stops the model turn but not necessarily spawned shells (SC-004).
- **Alternatives**: `psutil` (new dependency; rejected unless platform paths prove flaky).
- **Open item**: confirm runtime PID access on the SDK client during implementation; if
  unavailable, pass a launcher wrapper via `cliPath`-independent process-group setup.

## R5 Permission handling

- **Decision**: Handler denies every request not read-only inside the working directory
  (conservative stand-in for feature 07); never `PermissionHandler.approve_all`.
- **Alternatives**: approve-all (forbidden by constitution V).

## R6 Capabilities

- **Decision**: set `envInjection`, `effortControl`, `stopReasonReporting`,
  `resolvedModelReporting` true; `backgroundWork` `unobserved`; all else unchanged.
- **Rationale**: each is enforced and tested here (Principle II).

## R7 Timing

- **Decision**: keep 2 s cancel and 10 min long-run targets; shell-output activity window 5 s.
