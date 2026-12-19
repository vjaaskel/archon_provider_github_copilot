# Tasks: Provider Handshake and Wire Protocol

**Input**: Design documents from `/specs/001-provider-handshake/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/stdio-jsonrpc.md, quickstart.md

**Tests**: Included. Constitution principle VI requires a failing test before implementation, and plan.md orders tests before code. Write each test task first and confirm it fails before its implementation task.

**Organization**: Tasks are grouped by user story. Every new `.py` file MUST start with the `#` copyright header from `.mit-copyright.txt` (current year) followed by a blank line. Code MUST stay Python 3.11 compatible (no PEP 695, no `typing.override`) and use no `print()`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Maps the task to a user story from spec.md

## Path Conventions

Single project, `src/` layout: `src/archon_copilot/`, `tests/unit/`, `tests/integration/`, `contract/`, `conformance/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Align tooling with the constitution (Python 3.11) and add dependencies.

- [X] T001 Lower `requires-python` to `>=3.11` in `pyproject.toml`, `[tool.ruff] target-version` to `py311` and `[tool.mypy] python_version` to `3.11` (Complexity Tracking in plan.md; research R12)
- [X] T002 Add runtime dependency with `uv add pydantic` (v2) and dev dependencies with `uv add --group dev pytest pytest-asyncio jsonschema datamodel-code-generator`, updating `pyproject.toml` and `uv.lock`
- [X] T003 Add `github-copilot-sdk` pinned to an exact version (expected `==1.0.35`; confirm publisher on PyPI per research R9) with `uv add "github-copilot-sdk==<version>"`; do not import it in this feature
- [X] T004 Add the `archon-provider-github-copilot = "archon_copilot:main"` console script beside `archon-copilot` under `[project.scripts]` in `pyproject.toml` (FR-001)
- [X] T005 [P] Configure pytest in `pyproject.toml` (`testpaths = ["tests"]`, `asyncio_mode = "auto"`) and enable ruff rule `T20` (already covered by `select = ["ALL"]`; add per-file ignores for `tests/**` such as `S101` and `D`)
- [X] T006 [P] Create `tests/unit/` and `tests/integration/` directories with a shared `tests/conftest.py` providing a `spawn_provider` fixture that starts the `archon-provider-github-copilot` console script via `subprocess.Popen` with piped binary stdin/stdout/stderr

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Pinned contract, generated models, framing, writer and the server loop that every story depends on.

**CRITICAL**: No user story work can begin until this phase is complete.

- [X] T007 Fetch `packages/provider-contract/schema/provider-contract.schema.json` at Archon release tag `v0.20.2` (never `dev`) into `contract/provider-contract.schema.json` and record tag, `PROVIDER_PLUGIN_PROTOCOL` (read from the pinned package, expected 8, compare with the schema), and source URL in `contract/PIN.md` (research R1)
- [X] T008 Add a regeneration script `scripts/regen_contract_models.py` (copyright header; wrapped by a `uv run` command documented in `README.md`) that runs `datamodel-codegen` (Pydantic v2 output, draft 2020-12 input) from `contract/provider-contract.schema.json` into `src/archon_copilot/contract_models.py`, post-processing in the script (not by hand) if `schema0..schema14` unions need it (research R2, FR-013)
- [X] T009 Run the regeneration script to produce the committed `src/archon_copilot/contract_models.py` with a "GENERATED - do not edit" header; confirm a second run yields no diff (`git diff --exit-code src/archon_copilot/contract_models.py`, SC-005) and note the generated names for `ProviderPluginDescriptor`, `ProviderLogNotification`, the initialize request/response and `ProviderRpcMessage`
- [X] T010 [P] Write failing unit tests for the bounded line reader in `tests/unit/test_framing.py`: line of exactly 16 MiB (`PROVIDER_PLUGIN_MAX_MESSAGE_BYTES`) excluding newline is accepted; 16 MiB + 1 byte yields `Oversized` and following lines still parse; multi-byte UTF-8 split across read chunks decodes correctly; blank lines skipped; EOF yields `Eof`; final line without trailing newline handled
- [X] T011 [P] Write failing unit tests for the stdout writer in `tests/unit/test_writer.py`: each message is written as `bytes + b"\n"` and flushed; concurrent `write` calls from many tasks never interleave within a line
- [X] T012 Implement `src/archon_copilot/framing.py`: `FrameResult` (`Message(bytes)` | `Oversized` | `Eof`), a bounded reader that accumulates up to 16 MiB + newline, discards to the next newline on overflow, decodes UTF-8 per complete line, skips blank lines; a daemon reader thread over `sys.stdin.buffer` feeding an `asyncio.Queue` (research R3). Make T010 pass
- [X] T013 Implement `src/archon_copilot/writer.py`: `StdoutWriter` capturing `sys.stdout.buffer` at start, guarded by an `asyncio.Lock`, flushing per message, then redirecting `sys.stdout` to `sys.stderr` so library output cannot reach the protocol stream (research R5). Make T011 pass
- [X] T014 Implement `src/archon_copilot/server.py`: asyncio loop that reads frames, hands each `Message` to a dispatcher callable, writes the returned response through `StdoutWriter`, and on `Eof` drains pending writes and returns (research R4). Leave dispatcher injection so US1/US2 can plug in
- [X] T015 Implement `main()` in `src/archon_copilot/__init__.py`: run the server with `asyncio.run`, return exit code 0 on EOF, and on startup failure write diagnostics to stderr only and exit non-zero (FR-010). Keep the existing `archon-copilot` entry working

**Checkpoint**: Foundation ready; user stories can begin.

---

## Phase 3: User Story 1 - Archon connects and discovers the provider (Priority: P1) MVP

**Goal**: `initialize` returns ACP version 1 and a schema-valid descriptor with id `github-copilot`.

**Independent Test**: Send one `initialize` line to the executable; the response validates against the pinned schema and `agentCapabilities._meta.archon.id == "github-copilot"`; the Bun conformance handshake cases pass.

### Tests for User Story 1

- [X] T016 [P] [US1] Write failing unit tests in `tests/unit/test_descriptor.py`: serialised descriptor validates against `contract/provider-contract.schema.json` using `jsonschema`; `protocol` equals the value in `contract/PIN.md`; `id == "github-copilot"`; `displayName == "GitHub Copilot"`; capabilities declare no fork, hooks, MCP, skills or spend limit; `configSchema` has exactly `model` (string), `reasoningEffort` (string enum), `cliPath` (string), `protectedPaths` (array of string)
- [X] T017 [P] [US1] Write failing integration test in `tests/integration/test_initialize.py`: spawn the executable, send a valid `initialize` request, assert one response line with the same `id`, `protocolVersion == 1`, and `agentCapabilities._meta.archon` equal to the descriptor; also assert repeated `initialize` and `initialize` requesting a different ACP version both return the same response with `protocolVersion == 1` (research R8)

### Implementation for User Story 1

- [X] T018 [US1] Implement `src/archon_copilot/descriptor.py`: build the generated `ProviderPluginDescriptor` per data-model.md (`protocol` = pinned value, `id`, `displayName`, `version` from `importlib.metadata`, minimal `capabilities` with structured output `best-effort` only if the schema requires a value, static credentials placeholder, `configSchema`, `config` only if the schema has it) and the initialize response `{protocolVersion: 1, agentCapabilities: {_meta: {archon: descriptor}}}` with other ACP fields as required by the schema (FR-004, FR-005, FR-006)
- [X] T019 [US1] Implement `src/archon_copilot/dispatch.py`: parse the line to the generated request model, route `initialize` to the descriptor response with the request `id`, and register it in `server.py`. Make T016 and T017 pass
- [X] T020 [US1] Create the Bun conformance project in `conformance/` (`package.json` depending on `@archon/provider-contract` at the pinned version, a test file using `connectProvider` from `@archon/provider-contract/conformance` against `uv run archon-provider-github-copilot`) and make the handshake cases pass (FR-014, research R11); adjust the provider id constant only if Archon rejects `github-copilot` (research R10)

**Checkpoint**: US1 is functional and independently testable (MVP).

---

## Phase 4: User Story 2 - Malformed and unsupported traffic is handled predictably (Priority: P2)

**Goal**: Standard JSON-RPC errors for bad input; unknown notifications ignored; plugin keeps running.

**Independent Test**: Send each error case over stdio and assert the exact error code or absence of output.

### Tests for User Story 2

- [X] T021 [P] [US2] Write failing unit tests in `tests/unit/test_dispatch.py`: unknown method request -> `-32601` with same `id`; request with unknown params fields -> `-32602` with same `id`; unknown notification -> no output; invalid JSON -> `-32700` with `id: null`; bad envelope -> `-32600`; `Oversized` frame -> `-32600` with `id: null`
- [X] T022 [P] [US2] Write failing integration tests in `tests/integration/test_errors.py` against the executable: each case from T021 returns the exact code from `contracts/stdio-jsonrpc.md`; a line of 16 MiB + 1 byte yields `-32600` and a following valid `initialize` still succeeds; a request before `initialize` returns `-32601`; blank lines produce no output

### Implementation for User Story 2

- [X] T023 [US2] Extend `src/archon_copilot/dispatch.py`: map `json` decode errors to `-32700`, envelope validation errors and oversized frames to `-32600` (`id: null`), unknown request methods to `-32601`, Pydantic `extra="forbid"` validation errors on params to `-32602` (research R3b, R7), and unknown notifications to no output (FR-007, FR-008)
- [X] T024 [US2] Wire `Oversized` frames from `framing.py` through `server.py` to the error responses so the loop continues with later lines. Make T021 and T022 pass

**Checkpoint**: US1 and US2 both work independently.

---

## Phase 5: User Story 3 - Clean stdout and structured logging (Priority: P2)

**Goal**: `_archon/log` notifications with enum-valued bindings; stdout holds only JSON-RPC, even on startup failure; no credentials or prompt text in output.

**Independent Test**: Capture stdout across normal and failing runs and verify every line is valid JSON-RPC; trigger a log and verify its shape against the schema.

### Tests for User Story 3

- [X] T025 [P] [US3] Write failing unit tests in `tests/unit/test_logging.py`: emitted notification has `method == "_archon/log"` and validates against the schema's `ProviderLogNotification`; `level` and binding keys/values come only from the schema enums (read the allowed set from the pinned schema); messages are static and request params are never interpolated
- [X] T026 [P] [US3] Write failing integration tests in `tests/integration/test_stdout_purity.py`: every stdout line in a normal session and in a forced startup failure (for example an invalid environment setting or injected failure via env var) parses as a JSON-RPC message; stderr and logs contain neither a sentinel credential string nor a sentinel prompt string sent in request params

### Implementation for User Story 3

- [X] T027 [US3] Implement `src/archon_copilot/logging.py`: an emitter building the generated `ProviderLogNotification` (`level`, `msg`, enum-valued `bindings`) and writing through `StdoutWriter` (FR-009, FR-011, research R6)
- [X] T028 [US3] Emit `_archon/log` entries from `server.py`/`dispatch.py` for protocol events (for example, rejected unknown method, oversized frame) using only static messages and enum bindings; route startup-failure diagnostics in `main()` to stderr only. Make T025 and T026 pass

**Checkpoint**: US1-US3 work independently.

---

## Phase 6: User Story 4 - Prompt shutdown when Archon disconnects (Priority: P3)

**Goal**: Exit code 0 within 2 seconds of stdin EOF on Windows and Linux, leaving no orphan processes.

**Independent Test**: Start the plugin, close stdin, measure time to exit.

### Tests for User Story 4

- [X] T029 [P] [US4] Write failing integration test in `tests/integration/test_eof_exit.py`: spawn the executable, optionally complete an `initialize` exchange, close stdin, assert the process exits with code 0 within 2 seconds and that no child processes remain

### Implementation for User Story 4

- [X] T030 [US4] Verify and, if T029 fails, fix `server.py`/`framing.py` so EOF drains pending writes, the reader thread is a daemon and the loop returns without `os._exit` (research R4). Make T029 pass on Windows and Linux

**Checkpoint**: All user stories are independently functional.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T031 [P] Update `README.md` with the regeneration command, the pin (tag `v0.20.2`, protocol), test and conformance commands, and the supported Python version (3.11+)
- [X] T032 [P] Add a CI workflow `.github/workflows/ci.yml` with a Windows and Linux matrix on Python 3.11 running ruff, mypy `--strict`, pytest, the regeneration no-diff check, and the Bun conformance harness (FR-015, constitution VI)
- [X] T033 Run `.\.venv\Scripts\python.exe -m ruff check`, `-m mypy src` and `-m pytest`; fix findings (including the copyright header on every new `.py` file)
- [X] T034 Run the `quickstart.md` validation end to end (regeneration no-diff, manual smoke over stdio, `cd conformance; bun install; bun test`)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none; T002-T003 depend on T001.
- **Foundational (Phase 2)**: depends on Setup; blocks all stories. Order: T007 -> T008 -> T009; T010/T011 parallel with T007-T009; T012 after T010; T013 after T011; T014 after T012, T013; T015 after T014.
- **User Stories (Phase 3+)**: depend on Phase 2. US1 first (MVP); US2 extends `dispatch.py` from US1 (T023 after T019); US3 depends on the writer and loop only; US4 depends on the loop only.
- **Polish (Phase 7)**: after the desired stories are complete.

### Within Each Story

- Tests first and failing, then implementation, then conformance or integration checks.

### Parallel Opportunities

- Setup: T005, T006.
- Foundational: T010 and T011 together; T012 and T013 together.
- After Phase 2: US3 (T025-T028) and US4 (T029-T030) can proceed in parallel with US1; US2 needs T019 first.
- Test tasks within a story marked [P] (different files).

## Parallel Example: User Story 1

```text
Task: "Write failing unit tests in tests/unit/test_descriptor.py"
Task: "Write failing integration test in tests/integration/test_initialize.py"
```

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1 and Phase 2.
2. Complete Phase 3 (US1).
3. Stop and validate: `initialize` smoke test and Bun handshake conformance.

### Incremental Delivery

1. Setup + Foundational.
2. US1 (handshake) -> validate.
3. US2 (errors) -> validate.
4. US3 (logging, stdout purity) -> validate.
5. US4 (EOF exit) -> validate.
6. Polish and CI on Windows and Linux.

## Notes

- `contract_models.py` is generated and MUST NOT be hand-edited.
- Do not edit `.copier-answers.agent-instructions.yml` or `.agents/skills/`.
- Commit after each task or logical group.
