---

description: "Task list for Sessions, Streaming Turns and Cancellation"
---

# Tasks: Sessions, Streaming Turns and Cancellation

**Input**: Design documents from `/specs/003-sessions-turns/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/sessions-turns.md, quickstart.md

**Tests**: Included. Constitution Principle VI (Test-First) and the plan require failing fake-session replay tests before each implementation branch; write each test first and confirm it fails.

**Organization**: Tasks are grouped by user story. Every new `.py` file MUST start with the `.mit-copyright.txt` header as `#` comments (current year) followed by a blank line. Load the `nls-python` skill when editing Python. Wire types come from the generated `src/archon_copilot/contract_models.py` (never hand-edit).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story the task belongs to (US1–US4)

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependencies and scaffolding

- [X] T001 Verify `pytest-asyncio` is in the `dev` group of `pyproject.toml` (add with `uv add --group dev pytest-asyncio` if missing) and that asyncio mode is configured under `[tool.pytest.ini_options]`
- [X] T002 [P] Create empty-but-licensed modules `src/archon_copilot/sessions.py`, `src/archon_copilot/turn.py`, `src/archon_copilot/events.py`, `src/archon_copilot/permissions.py`, `src/archon_copilot/procs.py` (copyright header plus module docstring only)
- [X] T003 [P] Read generated dataclasses in the pinned SDK (`copilot/generated/session_events.py`, `copilot/session.py`, `copilot/client.py`, v1.0.35) and record exact payload attribute names (`tool_call_id`, `delta_content`, shell output, error fields) and runtime PID access as short comments in `tests/fakes.py` where the fake events are defined (resolves the R2/R4 open items)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Fakes, registry, dispatch routing and capability changes that every story needs

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 Extend `tests/fakes.py` with `FakeSession` (`on(handler)`, `send(prompt)`, `abort()`, scripted event replay, controllable idle/error) and extend the fake client with `create_session(...)` capturing `working_directory`, `model`, `reasoning_effort`, `streaming`, `system_message`, `on_permission_request`, plus `env` on the client, `stop`/`force_stop`; add helpers to build recorded event streams
- [X] T005 [P] Write failing unit test `tests/unit/test_descriptor.py` additions: `backgroundWork == "unobserved"`; `envInjection`, `effortControl`, `stopReasonReporting`, `resolvedModelReporting` are `true`; nothing else widened
- [X] T006 Update `src/archon_copilot/descriptor.py` to set `backgroundWork: "unobserved"` and the four capability flags to `true` (FR-012); make T005 pass
- [X] T007 Implement `SessionRecord` (`session_id`, `client`, `session`, `cwd`, `model`, `reasoning_effort`, `active_turn`) and the in-memory registry `dict[str, SessionRecord]` with lookup raising a protocol error (`-32602`) for unknown ids in `src/archon_copilot/sessions.py`
- [X] T008 Add routing in `src/archon_copilot/dispatch.py` for request `session/new`, request `session/prompt` and notification `session/cancel` (unknown cancel id ignored, no reply); invalid params → `-32602`; chunk notifications go through the single writer in `src/archon_copilot/writer.py`
- [X] T009 [P] Write failing unit tests for the permission handler in `tests/unit/test_permissions.py`: deny everything that is not read-only inside the working directory, never approve blindly, never `approve_all`
- [X] T010 Implement the conservative permission handler in `src/archon_copilot/permissions.py` (FR-011); make T009 pass

**Checkpoint**: Foundation ready - user story work can begin

---

## Phase 3: User Story 1 - Run a prompt turn and stream its progress (Priority: P1) 🎯 MVP

**Goal**: `session/new` creates one Copilot session; `session/prompt` streams mapped chunks and ends with exactly one `result` then one `settled`.

**Independent Test**: Replay a recorded stream for a prompt that writes a file through the fake session; assert chunk sequence, a single `result` and a single `settled`.

### Tests for User Story 1 ⚠️ (write first, must fail)

- [X] T011 [P] [US1] Unit tests for the pure event mapper in `tests/unit/test_events.py`: `assistant.message_delta`→`agent_message_chunk`, `assistant.reasoning_delta`→`agent_thought_chunk`, `tool.execution_start`→`tool_call`, `subagent.started/completed/failed`→`subtask`, `session.compaction_start/complete`→`compaction`, `session.warning`→`warning`, unknown kind→no chunks; chunks built with generated `ProviderChunkNotification` models
- [X] T012 [P] [US1] Unit tests for turn state in `tests/unit/test_turn.py`: text accumulation into result text (empty when none), `session.error` sets `errored` (`isError`), result emitted once, settled emitted after result when not cancelled and no observed work
- [X] T013 [P] [US1] Integration test `tests/integration/test_session_new.py`: `session/new` result `{ sessionId }`; fake client receives cwd, model, effort, env, `streaming=True`, `system_message={"mode": "append", ...}` (never `replace`; `systemPrompt` string forms appended too); invalid params → `-32602`
- [X] T014 [P] [US1] Integration test `tests/integration/test_prompt_turn.py`: replay a file-writing stream through the dispatcher; assert in-order chunks, exactly one `result` then one `settled`, response `stopReason: end_turn` sent after `result`; two prompts reuse the same single Copilot session; unknown `sessionId` → `-32602`; failed send → error `result`; no final message → empty text; unknown event ignored

### Implementation for User Story 1

- [X] T015 [P] [US1] Implement the pure SDK event → chunk mapper in `src/archon_copilot/events.py` (R2 table; FR-004) using generated contract models
- [X] T016 [P] [US1] Implement the `Turn` state object (`text_parts`, `errored`, `cancelled`, `done`, result building `{sessionId, text, isError?, stopReason}`; never set `cost`/`tokens`) in `src/archon_copilot/turn.py` (FR-005, FR-007)
- [X] T017 [US1] Implement `create_session` orchestration in `src/archon_copilot/sessions.py`: one `CopilotClient` per Archon session carrying request `env`, then `create_session(working_directory, model, reasoning_effort, streaming=True, system_message append, on_permission_request=handler)` (FR-001, FR-002; depends on T007, T010)
- [X] T018 [US1] Implement `run_turn` in `src/archon_copilot/sessions.py`: one asyncio task per turn, `session.on` handler pushing to an `asyncio.Queue` consumed in order, `session.send(prompt)`, await idle/error event, emit `result` then `settled`, return `stopReason` (FR-003, FR-007; depends on T015, T016, T017)
- [X] T019 [US1] Wire `session/new` and `session/prompt` handlers in `src/archon_copilot/dispatch.py` to `sessions.py`; ensure stdout carries only JSON-RPC and no prompt text/credentials are logged (FR-013)

**Checkpoint**: User Story 1 works independently (MVP)

---

## Phase 4: User Story 2 - Tool calls are always closed exactly once (Priority: P1)

**Goal**: Every opened tool call receives exactly one terminal `tool_call_update` before `result`.

**Independent Test**: Replay normal, missing-completion, duplicate-completion and error/abort streams; assert one closing update per tool call id.

### Tests for User Story 2 ⚠️

- [X] T020 [P] [US2] Unit tests in `tests/unit/test_turn.py` (tool bookkeeping): completion closes once (`completed`/`failed`); duplicate completion dropped via `closed_tools`; open calls at idle closed before `result` (`failed` if errored else `completed`); output after close ignored
- [X] T021 [P] [US2] Integration replays in `tests/integration/test_tool_calls.py` for normal, missing, duplicate and error-ended turns asserting exactly one closing update per id (SC-002)

### Implementation for User Story 2

- [X] T022 [US2] Add `ToolCall` (`tool_call_id`, `name`, `last_output_at`), `open_tools`/`closed_tools` and exactly-once close logic to `src/archon_copilot/turn.py` (FR-009)
- [X] T023 [US2] Map `tool.execution_complete` to one terminal `tool_call_update` in `src/archon_copilot/events.py`, and close remaining open tools before emitting `result` in `src/archon_copilot/sessions.py`

**Checkpoint**: US1 and US2 both pass independently

---

## Phase 5: User Story 4 - Cancel a running turn (Priority: P1)

**Goal**: Cancel aborts the turn within 2 s, closes open tool calls as `cancelled`, terminates descendant processes and suppresses `settled`.

**Independent Test**: Start a turn spawning a real descendant process, cancel mid-turn; assert stop, process gone, `cancelled` closes, no `settled`.

### Tests for User Story 4 ⚠️

- [X] T024 [P] [US4] Unit tests in `tests/unit/test_procs.py` for process-tree termination helper (POSIX process group / Windows `taskkill /T /F` on the runtime PID) using a real spawned child
- [X] T025 [P] [US4] Integration tests in `tests/integration/test_cancel.py`: abort called, open tools closed once as `cancelled`, `result` with `stopReason: cancelled`, no `settled`; cancel with no turn, twice, or after idle is a no-op; unknown id ignored
- [X] T026 [P] [US4] Real-process test `tests/integration/test_cancel_processes.py`: descendant process gone and streaming stops within 2 s of cancel (SC-004)

### Implementation for User Story 4

- [X] T027 [P] [US4] Implement descendant-process termination in `src/archon_copilot/procs.py` (no new dependency; `os.killpg` with `start_new_session` on POSIX, `taskkill /T /F` on Windows; `force_stop` of the client as fallback)
- [X] T028 [US4] Implement `cancel_turn` in `src/archon_copilot/sessions.py`: set `cancelled`, call `session.abort()`, cancel the turn task, close open tools once as `cancelled`, emit `result` (stopReason cancelled), skip `settled`, terminate descendants; idempotent (FR-010; depends on T022, T027)
- [X] T029 [US4] Route `session/cancel` in `src/archon_copilot/dispatch.py` to `cancel_turn` and ensure the pending `session/prompt` response returns `stopReason: cancelled`

**Checkpoint**: Cancellation works independently

---

## Phase 6: User Story 3 - Long tool runs do not trip the idle watchdog (Priority: P2)

**Goal**: Tool progress/shell output produces heartbeats and counts as observed work blocking `settled`.

**Independent Test**: Replay a long shell command with periodic output; assert heartbeats throughout and no `settled` while output is recent.

### Tests for User Story 3 ⚠️

- [X] T030 [P] [US3] Unit tests in `tests/unit/test_events.py` and `tests/unit/test_turn.py`: `tool.execution_progress` / `tool.execution_partial_result` → `heartbeat` and `last_output_at` refresh; output after tool close ignored; settled suppressed when `last_output_at` is within the 5 s activity window
- [X] T031 [P] [US3] Integration replay `tests/integration/test_long_shell.py` with periodic shell output (fake clock): heartbeats throughout; no `settled` while output is recent, `settled` once stale (SC-003)

### Implementation for User Story 3

- [X] T032 [US3] Map progress/partial-result events to `heartbeat` and update `ToolCall.last_output_at` in `src/archon_copilot/events.py` and `src/archon_copilot/turn.py` (FR-006)
- [X] T033 [US3] Add observed-work check (shell output within the 5 s window) to the settled decision in `src/archon_copilot/turn.py` and use it in `src/archon_copilot/sessions.py` (FR-008)

**Checkpoint**: All user stories independently functional

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T034 [P] Add stdout-purity and no-prompt-text-in-logs checks for streaming turns in `tests/integration/test_stdout_purity.py` and `tests/unit/test_no_credential_leak.py`
- [X] T035 [P] Update `README.md` with the new methods, capability changes and conformance notes for turns/cancel (run against the built executable on Windows and Linux)
- [X] T036 Run the quickstart validation (`.\.venv\Scripts\python.exe -m pytest tests/unit tests/integration`) and the Archon conformance cases per `specs/003-sessions-turns/quickstart.md`
- [X] T037 Run `.\.venv\Scripts\prek.exe run --all-files` and fix every failure (re-run until all hooks pass; mypy covers `src` and `tests`, avoid `# type: ignore`)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)** → user stories → **Polish (7)**
- US1 (P1) first: it creates the turn runner the other stories extend.
- US2 depends on US1's `turn.py`/`sessions.py`; US4 depends on US2's tool bookkeeping (T022); US3 depends on US1 and the `ToolCall` model (T022).
- Suggested order: US1 → US2 → US4 → US3.

### Within Each Story

- Tests first and failing, then mapper/state, then orchestration, then dispatch wiring.
- Tasks touching the same file (`sessions.py`, `turn.py`, `events.py`, `dispatch.py`) are sequential.

### Parallel Opportunities

- Setup: T002, T003. Foundational: T005 with T009.
- US1 tests T011–T014 together; T015 with T016.
- US2 tests T020–T021; US4 tests T024–T026 and T027; US3 tests T030–T031.

## Parallel Example: User Story 1

```text
Task: "Unit tests for event mapper in tests/unit/test_events.py"
Task: "Unit tests for turn state in tests/unit/test_turn.py"
Task: "Integration test session/new in tests/integration/test_session_new.py"
Task: "Integration test prompt turn in tests/integration/test_prompt_turn.py"
```

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 Setup, Phase 2 Foundational
2. Phase 3 US1; stop and validate with the replay tests

### Incremental Delivery

1. Foundation → US1 (MVP) → US2 (exactly-once closes) → US4 (cancel) → US3 (watchdog/observed work) → Polish
2. Each story adds value without breaking previous ones; finish with the prek gate (T037).

## Notes

- Out of scope (FR-014): usage totals, failure classification, resume, structured output, permission policy, MCP, skills, plugins, hooks, tool restrictions.
- Never hand-edit `contract_models.py`; never use `approve_all`; stdout is JSON-RPC only.
