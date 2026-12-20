---

description: "Task list for Token Usage and Typed Failures"
---

# Tasks: Token Usage and Typed Failures

**Input**: Design documents from `/specs/004-usage-failures/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/usage-failures.md

**Tests**: Included. The constitution (Principle VI, Test-First) and plan.md require failing replay tests before each failure class and the usage sum.

**Organization**: Grouped by user story. Every new `.py` file starts with the `.mit-copyright.txt` header as `#` comments (current year) and a blank line. Finish with `.\.venv\Scripts\prek.exe run --all-files` passing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1, US2, US3

## Phase 1: Setup

- [X] T001 Read `src/archon_copilot/turn.py`, `src/archon_copilot/sessions.py` (`_drive`, `_consume`), `src/archon_copilot/events.py` and `tests/fakes.py` to confirm current `Turn.errored`, `build_result` and fake-session event builders before changing them
- [X] T002 [P] Confirm in `src/archon_copilot/contract_models.py` the exact fields of `TokenUsage`, `ProviderFailure`, `Class` and `ProviderChunk1` (`tokens`, `tokensUnknown`, `isError`, `failure`; no `cost`) and note any token-reporting capability flag for T030

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared event kind and fake-session builders used by all stories

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Add `Kind.USAGE = "assistant.usage"` to `src/archon_copilot/events.py`
- [X] T004 [P] Add event builders for `assistant.usage` (`input_tokens`, `output_tokens`, `reasoning_tokens`, `cache_read_tokens`, `cache_write_tokens`, `model`, `api_call_id`, `cost`) and `session.error` (`error_type`, `error_code`, `status_code`, `message`, optional `retry_after_ms`) in `tests/fakes.py`
- [X] T005 [P] Add a fake-session option in `tests/fakes.py` to end the stream without `session.idle`/error and to make `send()` raise, for stream-ended tests

**Checkpoint**: Foundation ready

---

## Phase 3: User Story 1 - See token usage for every turn (Priority: P1) 🎯 MVP

**Goal**: Every turn's `result` carries `tokens` summed over all `assistant.usage` events, never `cost`.

**Independent Test**: A turn with several usage events yields `tokens` equal to the per-category sums, with no `cost`; failed turns keep usage accumulated so far.

### Tests for User Story 1 ⚠️ write first, ensure they FAIL

- [X] T006 [P] [US1] Unit tests in `tests/unit/test_usage.py`: sums across multiple events; `None`/missing categories count as 0; negative or non-integer values count as 0; `total` is the sum of input, output, cacheRead and cacheWrite (reasoning not added, research D2); one `calls` entry per event; SDK `cost` ignored; no events gives no tokens
- [X] T007 [P] [US1] Unit tests in `tests/unit/test_turn.py`: `build_result` includes `tokens` once a usage event arrived, `tokensUnknown: true` otherwise, never sets `cost`, and keeps tokens on a failed turn
- [X] T008 [P] [US1] Integration test in `tests/integration/test_prompt_turn.py`: a fake-session turn with a tool loop (multiple usage events) produces a single `result` chunk whose `tokens` equal the sums and has no `cost`

### Implementation for User Story 1

- [X] T009 [US1] Create `src/archon_copilot/usage.py` with `UsageTotals` (input, output, cache_read, cache_write, reasoning, calls list) per data-model.md, an `add(event_data)` method treating `None`, negative and non-int values as 0, and a method returning the contract `TokenUsage` (`input`, `output`, `cacheRead`, `cacheWrite`, `total`, `calls`); never set `cost`
- [X] T010 [US1] In `src/archon_copilot/turn.py` add a `usage: UsageTotals` field to `Turn`, feed it from `process` on `Kind.USAGE` events (emit no chunk for them), and make `build_result` add `tokens` (or `tokensUnknown: true` when no usage event arrived) for every result
- [X] T011 [US1] Record a real or captured reasoning-model `assistant.usage` event and verify `output_tokens >= reasoning_tokens`; if not, add reasoning to `output` in `src/archon_copilot/usage.py` and update research D2

**Checkpoint**: US1 works and is testable independently

---

## Phase 4: User Story 2 - Receive an actionable typed failure (Priority: P1)

**Goal**: Every failed turn ends with exactly one `result` having `isError: true` and a contract `failure` classified from structured fields only.

**Independent Test**: Replay each recorded error signal and assert the expected `failure.class`, `retryAfterMs` and `evidence`.

### Tests for User Story 2 ⚠️ write first, ensure they FAIL

- [X] T012 [P] [US2] Unit tests in `tests/unit/test_failures.py` for `classify_error`: auth (no-account code, HTTP 401/403) → `auth`; quota → `quota_exhausted`; rate limit → `rate_limited` with and without `retryAfterMs`; invalid delay (negative, non-numeric, out of contract range) omitted; request-too-large code or HTTP 413 → `unknown` with the code in `evidence`; configuration/startup → `misconfigured`; unmatched → `unknown`
- [X] T013 [P] [US2] Unit test in `tests/unit/test_failures.py`: changing only `message` never changes class or `evidence`, and `evidence` (min length 1, fallback `errorType=unknown`) never contains message, stack, url, prompt text or credentials (FR-005, FR-016, SC-004)
- [X] T014 [P] [US2] Unit tests in `tests/unit/test_turn.py`: `failure` set from a `session.error` event, `errored` is true iff `failure` is set, a specific error is not overwritten by stream-ended, cancelled turns have no `failure`
- [X] T015 [P] [US2] Integration tests in `tests/integration/test_errors.py`: for each class (auth, quota, rate limit with and without delay, request too large, misconfigured, unknown) the turn emits exactly one `result` with `isError: true`, a schema-valid `failure`, open tools closed as `failed`, and kept usage
- [X] T016 [P] [US2] Integration tests in `tests/integration/test_errors.py`: stream ending without idle or error, and `send()` failing, yield `failure.class == "transient"` with evidence `stream_ended_without_result`; cancelled turn yields no failure; error plus missing completion yields the specific class

### Implementation for User Story 2

- [X] T017 [US2] Create `src/archon_copilot/failures.py` with a pure `classify_error(data) -> ProviderFailure` using a single constant table of `error_type`/`error_code` strings plus `status_code` fallback (401/403 auth, 429 rate, 413 too large) per research D3; read `message` nowhere
- [X] T018 [US2] In `src/archon_copilot/failures.py` build `evidence` from `errorType`, `errorCode`, `statusCode` only (e.g. `errorType=rate_limit;status=429`, absent parts omitted, fallback `errorType=unknown`) and read the optional retry delay defensively via `getattr`, accepting only a non-negative integer within the contract range and only for `rate_limited` (research D4, D5)
- [X] T019 [US2] Confirm the exact SDK `error_type`/`error_code` strings from a recorded or captured session and finalize the table in `src/archon_copilot/failures.py`; record the strings used in `tests/fakes.py`
- [X] T020 [US2] In `src/archon_copilot/turn.py` add `failure: ProviderFailure | None`, set it from `session.error` events via `classify_error`, make `errored` true iff `failure` is set, and make `build_result` add `isError: true` and `failure` for failed turns while still closing open tools as `failed`
- [X] T021 [US2] In `src/archon_copilot/sessions.py` (`_drive`/`_consume`) set a `transient` failure with evidence `stream_ended_without_result` when the stream ends or `send()` fails without idle or error and the turn is not cancelled; never override an existing failure; no retries (FR-015)
- [X] T022 [US2] Check that logs and `build_result` never include `message`, stack, url or prompt text for failed turns; extend `tests/integration/test_turn_privacy.py` and `tests/unit/test_no_credential_leak.py` with an error whose `message` holds a secret and prompt text

**Checkpoint**: US1 and US2 both work independently

---

## Phase 5: User Story 3 - Honest capability declaration (Priority: P2)

**Goal**: Descriptor stays honest: no cost reporting or spend limit; token reporting declared only if the pinned contract has a flag.

**Independent Test**: Read the descriptor and run the usage and failure conformance cases.

- [X] T023 [P] [US3] Test in `tests/unit/test_descriptor.py` asserting `costReporting` and `costControl` are `false`
- [X] T024 [US3] In `src/archon_copilot/descriptor.py` verify flags are unchanged; if T002 found a token-reporting flag in the pinned schema, declare it (only after US1 tests pass) and assert it in T023's test
- [X] T025 [US3] Run the Archon failure and usage conformance cases (see `quickstart.md`) on Windows and fix any failures

**Checkpoint**: All stories functional

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T026 [P] Update `README.md` with token usage and failure class behaviour, including the request-too-large and stream-ended mappings
- [X] T027 Run every scenario in `specs/004-usage-failures/quickstart.md` and fix discrepancies
- [X] T028 Run `.\.venv\Scripts\prek.exe run --all-files`, fix all failures (ruff, mypy, markdownlint, yamllint, license headers) and re-run until all hooks pass; run `.\.venv\Scripts\python.exe -m pytest`

---

## Dependencies & Execution Order

- Setup (Phase 1) → Foundational (Phase 2) → user stories → Polish
- US1 and US2 are independent after Phase 2 but both edit `turn.py` (T010, T020): do T010 first, then T020
- US3 depends on US1 and US2 (T025 needs both)
- Within a story: tests (fail first) → modules → `turn.py` → `sessions.py`

### Parallel Opportunities

- T002 with T001; T004 with T005
- US1 tests T006–T008 together; US2 tests T012–T016 together
- T017/T018 (`failures.py`) in parallel with T009 (`usage.py`)

## Parallel Example: User Story 2

```text
Task: "Unit tests for classify_error in tests/unit/test_failures.py"
Task: "Unit tests for Turn failure in tests/unit/test_turn.py"
Task: "Integration error-class tests in tests/integration/test_errors.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 and 2
2. Phase 3 (usage summing); stop and validate with its tests

### Incremental Delivery

1. Add US2 (typed failures), validate independently
2. Add US3 (capability check and conformance)
3. Polish and run prek

## Notes

- Never read `message` for classification or evidence; never set `cost`
- Contract class names override spec names (FR-013); mapping in research D3
- Exactly one `result` per turn
