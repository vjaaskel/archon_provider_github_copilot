---

description: "Task list for Session resume"
---

# Tasks: Session resume

**Input**: Design documents from `/specs/005-session-resume/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/session-resume.md, quickstart.md

**Tests**: Included. Constitution principle VI (Test-First) and FR-011 require automated tests; write each test first and see it fail.

**Organization**: Grouped by user story. Every new `.py` file starts with the `.mit-copyright.txt` header (current year, `#` comments, blank line after). Load the `nls-python` skill when editing Python. Finish with `.\.venv\Scripts\prek.exe run --all-files` passing.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

**Purpose**: Confirm baseline and locate the code to extend

- [X] T001 Run `.\.venv\Scripts\python.exe -m pytest tests` and confirm the baseline is green; read `src/archon_copilot/sessions.py`, `src/archon_copilot/turn.py`, `src/archon_copilot/dispatch.py`, `src/archon_copilot/descriptor.py` and `tests/fakes.py` to learn the existing `SessionRecord`, session manager and fake client

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Fake client support and record fields shared by all stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 Extend the fake client in `tests/fakes.py` with `resume_session(session_id, **options)` (returns a fake session with that id and keeps the prior conversation history, records the options it received, can be told to raise) and `get_session_metadata(session_id)` (returns metadata for known ids, `None` for unknown ids, raises `JsonRpcError(-32603)` for blank/malformed ids, can be told to raise other errors); expose a counter of model calls (`send`) so tests can assert zero model calls
- [X] T003 Add `resumed: bool = False` and `not_found: bool = False` fields to `SessionRecord` in `src/archon_copilot/sessions.py`, and allow `session` to be `None` for a stub (data-model.md)

**Checkpoint**: Foundation ready

---

## Phase 3: User Story 1 - Continue an earlier conversation (Priority: P1) 🎯 MVP

**Goal**: `session/new` with a known `resumeSessionId` resumes the Copilot session; results carry `sessionId` and `resumed: true`.

**Independent Test**: Two turns against the fake client: the second, resuming the first turn's `sessionId`, sees the first turn's history and its result has `sessionId` equal to the requested id and `resumed: true`.

### Tests for User Story 1 ⚠️ write first, ensure they FAIL

- [X] T004 [P] [US1] Unit tests in `tests/unit/test_resume.py`: known id calls `get_session_metadata` then `resume_session` once with the request's working directory, model, reasoning effort, `streaming=True`, system message and a permission handler (FR-002, research D2, Constitution V); `create_session` is not called; the `SessionRecord` has `resumed=True`; the `session/new` response `sessionId` equals the requested id
- [X] T005 [P] [US1] Unit tests in `tests/unit/test_turn.py`: a result from a resumed session carries `sessionId` and `resumed: true`; a fresh-session result carries `sessionId` and omits `resumed`; a failed turn result still carries `sessionId` (FR-001)
- [X] T006 [P] [US1] Unit tests in `tests/unit/test_resume.py`: a resumed turn streams, reports usage, maps typed failures and cancels like a fresh turn, and after cancellation the same id can be resumed again (FR-009, spec edge cases)
- [X] T007 [P] [US1] Integration test in `tests/integration/test_resume.py` (follow `tests/integration/test_session_new.py` and `test_prompt_turn.py` patterns): over stdio, turn 1 states a fact, turn 2 on `session/new` with `resumeSessionId` recalls it and the result has `resumed: true` (SC-001)

### Implementation for User Story 1

- [X] T008 [US1] In `src/archon_copilot/sessions.py`, implement the resume path in session creation: when the request has a non-blank `resumeSessionId`, call `client.get_session_metadata(id)` and, if found, `client.resume_session(id, on_permission_request=..., working_directory=..., model=..., reasoning_effort=..., streaming=True, system_message=...)` built from the current request exactly as `create_session` options are built; store the record with `resumed=True`; any failure of `resume_session` or of the metadata call other than `None`/`JsonRpcError` raises `SessionCreateError` (research D2, D3)
- [X] T009 [US1] In `src/archon_copilot/turn.py`, set `resumed=True` on the `result` chunk (`ProviderChunk1`) when the turn's session record is resumed; keep `sessionId` set from the session (research D5)
- [X] T010 [US1] Verify T004–T007 pass: `.\.venv\Scripts\python.exe -m pytest tests -k resume`

**Checkpoint**: US1 works and is independently testable (MVP)

---

## Phase 4: User Story 2 - Recover when the session no longer exists (Priority: P1)

**Goal**: Unknown/blank/malformed resume ids yield a "session not found" result with zero model calls; other failures stay typed.

**Independent Test**: `session/new` with `resumeSessionId: "does-not-exist"` succeeds; the first `session/prompt` yields exactly one `result` with `sessionNotFound: true`, no `settled`, no model call; a following fresh `session/new` works.

### Tests for User Story 2 ⚠️ write first, ensure they FAIL

- [X] T011 [P] [US2] Unit tests in `tests/unit/test_resume.py`: metadata `None` → stub record (`not_found=True`, generated uuid4 id, no Copilot session opened, `resume_session` never called, client stopped); blank (`""`, whitespace) id → same without calling metadata; `JsonRpcError` from metadata → same (FR-004, FR-006, data-model validation rules)
- [X] T012 [P] [US2] Unit tests in `tests/unit/test_resume.py`: prompt on a stub makes zero model calls and emits exactly one chunk `{type: result, text: "", stopReason: end_turn, tokensUnknown: true, sessionNotFound: true}` with no `sessionId`, `isError`, `failure` or `settled`; the stub is removed afterwards; a fresh `session/new` without a resume id then behaves normally and returns a new session id (FR-007)
- [X] T013 [P] [US2] Unit tests in `tests/unit/test_resume.py`: a non-`JsonRpcError` metadata error (e.g. timeout, process exit) and a failing `resume_session` raise `SessionCreateError` (`-32603` "Could not create the session") and never produce `sessionNotFound`; the not-found decision never inspects message text, e.g. a `JsonRpcError` with a misleading message and a generic error with message "Session not found" are classified purely by type (FR-005, FR-006, SC-003)
- [X] T014 [P] [US2] Integration test in `tests/integration/test_resume.py`: over stdio, resume of an unknown id then prompt yields a single `sessionNotFound` result with zero model calls, then a fresh session/turn succeeds (SC-002)

### Implementation for User Story 2

- [X] T015 [US2] In `src/archon_copilot/sessions.py`, treat blank id, metadata `None`, or `JsonRpcError` from `get_session_metadata` as not found: register a stub `SessionRecord` (`session=None`, `not_found=True`, `session_id=str(uuid4())`), stop the client, and return the stub id from `session/new`; never read exception message text (research D3, D4)
- [X] T016 [US2] In `src/archon_copilot/sessions.py` (prompt entry) and `src/archon_copilot/turn.py`, short-circuit prompts on a stub record: emit the single not-found `result` chunk via the writer, return `stopReason: end_turn`, emit no `settled`, make no model call, and remove the stub (contract session-resume.md)
- [X] T017 [US2] Ensure closing/cancel/shutdown paths in `src/archon_copilot/sessions.py` handle stub records (`session is None`) without errors
- [X] T018 [US2] Verify T011–T014 pass: `.\.venv\Scripts\python.exe -m pytest tests -k "resume or not_found"`

**Checkpoint**: US1 and US2 both work

---

## Phase 5: User Story 3 - Honest capability declaration (Priority: P2)

**Goal**: Handshake declares `sessionResume: true`, omits `sessionFork`; fork requests are rejected.

**Independent Test**: `initialize` shows `sessionResume: true` with no `sessionFork`; `session/new` with `forkSession: true` returns `-32602`.

### Tests for User Story 3 ⚠️ write first, ensure they FAIL

- [X] T019 [P] [US3] Update `tests/unit/test_descriptor.py` and `tests/integration/test_initialize.py`: capabilities include `sessionResume: true` and do not include `sessionFork` (FR-008, SC-005)
- [X] T020 [P] [US3] Tests in `tests/unit/test_dispatch.py` and `tests/integration/test_resume.py`: `session/new` with `forkSession: true` (with or without `resumeSessionId`) returns JSON-RPC error `-32602` "Unsupported request", opens no Copilot session and is not treated as a resume

### Implementation for User Story 3

- [X] T021 [P] [US3] Set `sessionResume: true` in the capabilities in `src/archon_copilot/descriptor.py`; leave `sessionFork` omitted
- [X] T022 [US3] Reject `forkSession: true` in `src/archon_copilot/dispatch.py` (or the session creation entry it calls) with `-32602` "Unsupported request" before any client work
- [X] T023 [US3] Verify T019–T020 pass: `.\.venv\Scripts\python.exe -m pytest tests -k "capabilities or fork or descriptor or initialize"`

**Checkpoint**: All user stories functional

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T024 [P] Add a test in `tests/unit/test_no_credential_leak.py` or `tests/integration/test_stdout_purity.py` asserting no prompt text or session credentials are logged and stdout stays protocol-only during resume and not-found flows (FR-010)
- [X] T025 [P] Update `README.md` to document session resume, the not-found behaviour and that fork is unsupported
- [X] T026 Run the quickstart automated validation: `.\.venv\Scripts\python.exe -m pytest tests` then `.\.venv\Scripts\prek.exe run --all-files`; fix every failure and re-run until all hooks pass (verify no `# type: ignore`, copyright headers present)
- [X] T027 Run the quickstart manual check against real Copilot if authenticated (`specs/005-session-resume/quickstart.md`), recording any deviation from research D3/D4 assumptions (verified 2026-12-20: no deviation)

---

## Dependencies & Execution Order

- **Setup (T001)** → **Foundational (T002, T003)** → user stories → **Polish**.
- **US1 (P1)**: after Foundational. **US2 (P1)**: after Foundational; shares `sessions.py` with US1, so implement T015 after T008. **US3 (P2)**: independent of US1/US2 (touches `descriptor.py`, `dispatch.py`).
- Within a story: tests first (must fail), then implementation, then verify task.
- T002 and T003 touch different files and can run in parallel.

## Parallel Example

```text
# After Foundational:
US1 tests:  T004, T005, T006, T007  (T004/T006 share test_resume.py; coordinate edits)
US3 work:   T019, T020, T021        (different files from US1/US2)
US2 tests:  T011, T012, T013, T014
```

## Implementation Strategy

### MVP First

1. Phases 1–2, then Phase 3 (US1). Stop and validate with `pytest -k resume`.

### Incremental Delivery

1. Add US2 (stale ids recover; also P1) → validate.
2. Add US3 (capability honesty, fork rejection) → validate.
3. Polish, prek, manual check.

## Notes

- Never hand-edit `contract_models.py`; use generated `ProviderChunk1` fields `resumed` and `sessionNotFound`.
- `sessionResume` must only be declared once US1/US2 tests pass (Constitution II); land T021 last if shipping incrementally.
