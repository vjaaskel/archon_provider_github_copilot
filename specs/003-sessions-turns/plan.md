# Implementation Plan: Sessions, Streaming Turns and Cancellation

**Branch**: `003-sessions-turns` | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/003-sessions-turns/spec.md`

## Summary

Add `session/new`, `session/prompt` and `session/cancel`. `session/new` starts a
`CopilotClient` (carrying the request `env`) and creates one Copilot session with
`working_directory`, `model`, `reasoning_effort`, `streaming=True`, an `append`-mode system message
and a conservative permission handler. `session/prompt` runs one cancellable asyncio task per turn
that subscribes through `session.on(...)`, maps events to `_archon/chunk` notifications via a pure
event mapper, tracks open tool calls and observed work in a turn state object, and ends with one
`result` then (unless cancelled or busy) `settled`. `session/cancel` calls `session.abort()`,
closes open tool calls as `cancelled`, terminates descendant processes and suppresses `settled`.

## Technical Context

**Language/Version**: Python, minimum 3.11 (constitution); local 3.14.

**Primary Dependencies**: `pydantic` v2; `github-copilot-sdk` 1.0.35 (pinned).

**Storage**: In-memory session registry only.

**Testing**: `pytest`, `pytest-asyncio`; fake Copilot client/session replaying recorded event
streams; Archon conformance harness against the built executable.

**Target Platform**: Windows and Linux, stdio child process of Archon.

**Project Type**: CLI / stdio protocol plugin (single project).

**Performance Goals**: cancel stops streaming within 2 s; a 10 min shell run with periodic output
never trips the watchdog.

**Constraints**: stdout only JSON-RPC via the single writer; chunk order equals event order; no
credentials or prompt text in logs.

**Scale/Scope**: one Archon connection, a few concurrent sessions, one active turn per session.

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status |
| --- | --- |
| I Contract Fidelity | Pass: chunks built with generated `ProviderChunkNotification` models. |
| II Honest Capabilities | Pass: only `envInjection`, `effortControl`, `stopReasonReporting`, `resolvedModelReporting` widen; `backgroundWork` becomes `unobserved`. |
| III Protocol Hygiene | Pass: single writer; unknown session id is a protocol error; no prompt text logged. |
| IV Turn Lifecycle | Pass: core of this feature. |
| V Secure by Default | Pass: custom deny-by-default permission handler, no `approve_all`; protected-path hook deferred to feature 07. |
| VI Test-First | Pass: failing fake-session replay tests precede each branch; cancel test uses real descendants. |

The current descriptor declares `backgroundWork: "none"`; FR-012 requires `unobserved`, so it is
corrected here. No violations; Complexity Tracking not needed.

## Project Structure

### Documentation (this feature)

```text
specs/003-sessions-turns/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── sessions-turns.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/archon_copilot/
├── descriptor.py        # capability flags, backgroundWork=unobserved
├── dispatch.py          # route session/new, session/prompt, session/cancel
├── sessions.py          # new: registry, create/prompt/cancel orchestration
├── turn.py              # new: turn state (tool-call bookkeeping, result/settled)
├── events.py            # new: SDK event -> chunk mapping (pure)
├── permissions.py       # new: conservative permission handler
└── procs.py             # new: descendant-process termination
tests/
├── unit/                # events, turn state, permissions, procs
├── integration/         # dispatcher + fake session replays, cancel flows
└── fakes.py             # extend with FakeSession and recorded event streams
```

**Structure Decision**: single project; event mapping is pure and separate from turn state and
I/O so recorded streams replay deterministically.

## Complexity Tracking

No constitution violations.
