# Implementation Plan: Session resume

**Branch**: `005-session-resume` | **Date**: 2026-12-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-session-resume/spec.md`

## Summary

`session/new` with `resumeSessionId` resumes the Copilot session via `client.resume_session`, after a
structured pre-flight `get_session_metadata` check. Unknown ids produce a stub session whose first prompt
returns a single `result` with `sessionNotFound: true` and no model call. Results of resumed turns carry
`resumed: true`; every result already carries `sessionId`. The handshake declares `sessionResume: true`
and still omits `sessionFork`; `forkSession: true` is rejected with `-32602`. The live probe showed the SDK
gives no structured error for a missing session on resume (only text), hence the pre-flight (research D3).

## Technical Context

**Language/Version**: Python, minimum 3.11 (constitution); local 3.14.

**Primary Dependencies**: `pydantic` v2; `github-copilot-sdk` 1.0.35 (pinned).

**Storage**: N/A (Copilot keeps sessions; no provider persistence).

**Testing**: `pytest`, `pytest-asyncio`; fake client in `tests/fakes.py` extended with `resume_session` and
`get_session_metadata`; Archon conformance resume cases.

**Target Platform**: Windows and Linux, stdio child process of Archon.

**Project Type**: CLI / stdio protocol plugin (single project).

**Performance Goals**: one extra RPC (`getMetadata`) per resume.

**Constraints**: no message-text matching; no prompt text or credentials in logs; stdout only via the writer.

**Scale/Scope**: touches `sessions.py`, `descriptor.py`, `dispatch.py`, `turn.py`, `tests/fakes.py`.

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status |
| --- | --- |
| I Contract Fidelity | Pass: uses generated `resumeSessionId`, `resumed`, `sessionNotFound`; no hand-edited models. |
| II Honest Capabilities | Pass: `sessionResume` true only with conformance tests; `sessionFork` not declared and fork requests rejected. |
| III Protocol Hygiene | Pass: not-found derived from a structured `None`/`JsonRpcError`, never message text; no prompt logging. |
| IV Turn Lifecycle | Pass: resumed turns reuse the same driver; not-found stub emits no `settled`; cancellation unchanged. |
| V Secure by Default | Pass: the permission handler is re-attached on resume with the request cwd. |
| VI Test-First | Pass: failing fake-session tests precede each behaviour. |

No violations; Complexity Tracking not needed.

## Project Structure

### Documentation (this feature)

```text
specs/005-session-resume/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── session-resume.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/archon_copilot/
├── descriptor.py   # sessionResume: true
├── dispatch.py     # map fork rejection to -32602
├── sessions.py     # resume path, stub records, not-found result
└── turn.py         # resumed flag on the result
tests/
├── fakes.py        # resume_session, get_session_metadata
├── unit/           # resume, not found, failure separation, fork, capabilities
└── integration/    # conformance resume cases
```

**Structure Decision**: single project; extend the existing session manager rather than add a module.
