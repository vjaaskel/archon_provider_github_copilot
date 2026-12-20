---

description: "Task list for Structured output"
---

# Tasks: Structured output

**Input**: Design documents from `/specs/006-structured-output/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/structured-output.md, quickstart.md

**Tests**: Required (constitution Principle VI, Test-First): write each story's tests first and see them fail.

**Organization**: Grouped by user story. Every new `.py` file starts with the `#` copyright header from `.mit-copyright.txt`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1, US2, US3

## Phase 1: Setup

- [X] T001 Move `jsonschema` from dev-only to a runtime dependency with `uv add jsonschema` in `pyproject.toml` and `uv.lock` (keep 4.26.0 resolved)
- [X] T002 [P] Extend the fake session in `tests/fakes.py` so `send(prompt, response_schema=None)` records each `response_schema` and a way to assert no `send` happened

---

## Phase 2: Foundational (blocking)

**Purpose**: Plumbing that all stories depend on

- [X] T003 Add `response_schema: dict[str, Any] | None = None` keyword to `SessionLike.send` in `src/archon_copilot/credentials.py`
- [X] T004 Add `output_schema: dict[str, Any] | None = None` to `SessionRecord` in `src/archon_copilot/sessions.py` and fill it from `ProviderSessionRequest.outputFormat.schema_` on `session/new` (including resumed sessions); absent means feature inactive (FR-008)
- [X] T005 Create `src/archon_copilot/structured.py` (with copyright header) containing the `ValidationOutcome` dataclass (`ok: bool`, `value`, `reason: Literal["not_json", "empty", "schema_violation", "schema_invalid"] | None`) and stubs for `check_schema` and `validate_response`

**Checkpoint**: Foundation ready

---

## Phase 3: User Story 1 - Get a schema-conforming object (P1) 🎯 MVP

**Goal**: A session with `outputFormat` passes the schema to Copilot and returns the parsed object in `structuredOutput`.

**Independent Test**: Conforming response yields success with `structuredOutput`, plus text, session id and usage.

### US1 Tests (write first, must fail)

- [X] T006 [P] [US1] Unit tests for `validate_response` success cases (object, array, scalar values; booleans not accepted as numbers) in `tests/unit/test_structured.py`
- [X] T007 [P] [US1] Unit tests in `tests/unit/test_turn.py` that `Turn.build_result` with a validated value sets `structuredOutput` and keeps `text`, `sessionId`, `tokens`/`tokensUnknown`, `resumed`
- [X] T008 [P] [US1] Integration tests in `tests/integration/test_structured_output.py` (stdio harness): fake records `response_schema` equal to the supplied schema on every prompt; conforming response gives `structuredOutput`; resumed session behaves the same; no `outputFormat` gives a result without `structuredOutput` and `response_schema` is `None` (FR-008, SC-004)

### US1 Implementation

- [X] T009 [US1] Implement `validate_response(text, schema)` in `src/archon_copilot/structured.py`: `json.loads` on the exact text (no fence or prose stripping), then `Draft202012Validator(schema).validate`; return `ValidationOutcome(ok=True, value=...)`
- [X] T010 [US1] Update `Turn.build_result` in `src/archon_copilot/turn.py` to accept an optional validated value and set `structuredOutput` on the result chunk (field from generated `ProviderChunk1`)
- [X] T011 [US1] In the prompt path of `src/archon_copilot/sessions.py` (near `build_result` call, ~line 305) pass `response_schema=record.output_schema` to `session.send` and, when no failure and not cancelled, run `validate_response` via `asyncio.to_thread` before building the result (research D5)

**Checkpoint**: US1 works independently

---

## Phase 4: User Story 2 - Typed failure on mismatch (P1)

**Goal**: Non-conforming or unusable responses yield `schema_unmet` and never success.

**Independent Test**: Non-JSON, fenced, empty, wrong-type, missing-field and invalid-schema cases all give `isError: true`, `failure.class = "schema_unmet"`, no `structuredOutput`, usage kept, no retry.

### US2 Tests (write first, must fail)

- [X] T012 [P] [US2] Unit tests in `tests/unit/test_structured.py` for each reason: `not_json` (prose, code-fenced JSON, trailing text), `empty` (empty and whitespace-only), `schema_violation` (wrong type, missing required field), `schema_invalid` (e.g. `{"type": "nonsense"}`)
- [X] T013 [P] [US2] Unit tests in `tests/unit/test_turn.py` for `build_result` with a schema_unmet failure: `isError` true, `failure.class == "schema_unmet"`, evidence exactly `schema_unmet;reason=<reason>`, `stopReason == "end_turn"`, no `structuredOutput`, usage present
- [X] T014 [P] [US2] Integration tests in `tests/integration/test_structured_output.py`: each mismatch case yields the typed failure; invalid schema yields `schema_unmet` with `tokensUnknown` and the fake records no `send`; exactly one `send` per prompt (no retry, FR-007); other failures and cancellation are reported unchanged without validation (FR-010)
- [X] T015 [P] [US2] Privacy test in `tests/integration/test_structured_output.py` (pattern of `test_turn_privacy.py`): evidence, logs and stdout contain no response text, schema values or prompt text (FR-013)

### US2 Implementation

- [X] T016 [US2] Implement `check_schema` and the failure branches of `validate_response` in `src/archon_copilot/structured.py`: empty text -> `empty`; `json.JSONDecodeError` -> `not_json`; `jsonschema.ValidationError` -> `schema_violation`; `SchemaError` -> `schema_invalid`; never include exception messages or values
- [X] T017 [US2] Add a `schema_unmet` failure builder in `src/archon_copilot/structured.py` producing `Failure(class_=Class.schema_unmet, evidence="schema_unmet;reason=<reason>")` from the generated models, and make `Turn.build_result` in `src/archon_copilot/turn.py` accept it (set `isError`, `failure`, `stopReason: end_turn`; omit `structuredOutput`)
- [X] T018 [US2] In `src/archon_copilot/sessions.py` run `check_schema` before `session.send`; on failure skip the Copilot call and emit the `schema_unmet` result (`reason=schema_invalid`, `tokensUnknown`); skip validation when `turn.failure` or `turn.cancelled` is set (research D6, D7)

**Checkpoint**: US1 and US2 both work

---

## Phase 5: User Story 3 - Honest capability declaration (P2)

**Goal**: Descriptor stays `best-effort` with no correction declared.

**Independent Test**: `pytest tests\unit\test_descriptor.py`

- [X] T019 [US3] Add tests in `tests/unit/test_descriptor.py` asserting `structuredOutput == "best-effort"` and that `structuredOutputCorrection` is absent from the descriptor; change `src/archon_copilot/` descriptor code only if the tests fail
- [X] T020 [US3] Run the Archon structured-output conformance cases on Windows against the provider (in-process and built executable) per `specs/006-structured-output/quickstart.md` section 3 and fix any failures

**Checkpoint**: All stories complete

---

## Phase 6: Polish

- [X] T021 [P] Update `README.md` to document structured output (`outputFormat`, `schema_unmet`, best-effort, no provider retry)
- [X] T022 Run `.\.venv\Scripts\python.exe -m pytest` for the full suite and the quickstart.md commands
- [X] T023 Run `.\.venv\Scripts\prek.exe run --all-files`, fix all failures, and re-run until every hook passes

---

## Dependencies & Execution Order

- Phase 1 -> Phase 2 -> user stories -> Polish.
- US1 and US2 both edit `structured.py`, `turn.py`, `sessions.py`; do US1 first, then US2 (US2 extends US1's code paths).
- US3 is independent of US1/US2 code but T020 needs both done.
- Within a story: tests (fail) -> `structured.py` -> `turn.py` -> `sessions.py`.

### Parallel Opportunities

- T001 and T002; T006, T007, T008; T012, T013, T014, T015 (T014/T015 and T008 share a file: coordinate if parallel); T021.

```text
# US1 tests together:
Task: "T006 validate_response success tests in tests/unit/test_structured.py"
Task: "T007 build_result success tests in tests/unit/test_turn.py"
Task: "T008 integration tests in tests/integration/test_structured_output.py"
```

## Implementation Strategy

- **MVP**: Phases 1-3 (US1), validate independently.
- Then US2 (required before shipping; without it mismatches are untyped), then US3 and Polish.

## Notes

- Never hand-edit `contract_models.py`; avoid `# type: ignore`.
- No retry or re-prompt anywhere in the provider.
