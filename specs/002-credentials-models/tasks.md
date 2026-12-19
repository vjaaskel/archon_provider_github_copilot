# Tasks: Credentials and Model Listing

**Input**: Design documents from `/specs/002-credentials-models/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/credentials-models.md, quickstart.md

**Tests**: Included. Constitution principle VI (Test-First) requires fake-client tests for every branch; write them before implementation and confirm they fail.

**Organization**: Grouped by user story. New `.py` files MUST start with the `#` copyright header from `.mit-copyright.txt` (current year) followed by a blank line. Never hand-edit `src/archon_copilot/contract_models.py`. Avoid `# type: ignore`.

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Confirm `github-copilot-sdk` 1.0.35 is installed and importable (`CopilotClient`, `StdioRuntimeConnection`, `ModelInfo`, `JsonRpcError`, `ProcessExitedError`) via `.\.venv\Scripts\python.exe`; add `pytest-asyncio` with `uv add --group dev pytest-asyncio` in `pyproject.toml` if missing and set `asyncio_mode = "auto"` under `[tool.pytest.ini_options]`
- [X] T002 [P] Add `github-copilot-sdk` (pinned) to `additional_dependencies` of the mypy hook in `.pre-commit-config.yaml` if not already present

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Client factory abstraction, fake client, and failure classification shared by all stories.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 Create `src/archon_copilot/credentials.py` with a `CopilotClientFactory` Protocol (async creation of a client exposing `start()`, `stop()`, `get_auth_status()`, `list_models()`; use Protocols/`Any`, not `type: ignore`), a `FailureClass` enum (`not_connected`, `unusable`, `transient`, `unsupported`), and a `DEFAULT_TIMEOUT_SECONDS = 10` constant
- [X] T004 Create `tests/fakes.py` with a configurable fake Copilot client and factory (settable `isAuthenticated`, model list, exception to raise from `start`/`get_auth_status`/`list_models`, records constructor args such as `cliPath` and `github_token`, records `stop()` calls)
- [X] T005 [P] Write failing unit tests in `tests/unit/test_classification.py` for the R4 decision table: `ProcessExitedError`, `OSError`, `TimeoutError`, `RuntimeError`, generic `JsonRpcError`, and unknown exception → `transient`; `JsonRpcError.code == -32601` → `unsupported`; auth/forbidden code constant → `unusable`; assert classification never reads exception message text
- [X] T006 Implement `classify_exception(exc)` in `src/archon_copilot/credentials.py` using only exception type and `JsonRpcError.code`; define the auth/forbidden code set as a single constant, empty/default to `transient` until verified against a real runtime (R4 open item)
- [X] T007 Implement fixed credential-free evidence/reason phrases keyed by `FailureClass`, appended with exception type name and JSON-RPC code only, in `src/archon_copilot/credentials.py` (R5)
- [X] T008 Implement `build_client(factory, cli_path, github_token, env)` in `src/archon_copilot/credentials.py`: `StdioRuntimeConnection(path=cliPath)` when `cliPath` set, else default; `use_logged_in_user=True` and no token by default; pass host token only as `github_token`, never into `env`/`os.environ`; plus an async context helper that wraps start and calls in `asyncio.timeout(10)` and always calls `stop()` in `finally` (R3, R7)

**Checkpoint**: Foundation ready.

---

## Phase 3: User Story 1 - Archon learns whether the provider is ready (P1) 🎯 MVP

**Goal**: `_archon/check_credential` returns the correct status for every situation.

**Independent Test**: Dispatch `_archon/check_credential` against the fake client for each situation and assert `state`.

### Tests for User Story 1

- [X] T009 [P] [US1] Write failing unit tests in `tests/unit/test_check_credential.py` covering: unauthenticated → `not_connected`; authenticated with enabled model → `usable`; authenticated with empty model list → `unusable` (no seat); all models `policy.state == "disabled"` → `unusable` (policy block); `JsonRpcError` forbidden code → `unusable`; network/`TimeoutError`/`OSError`/`ProcessExitedError`/unknown exception → `check_failed` and never `not_connected`; `evidence` non-empty for `unusable` and `check_failed`; `source == "native"`
- [X] T010 [P] [US1] Write failing integration tests in `tests/integration/test_check_credential.py` driving the dispatcher with `_archon/check_credential` (valid `{}` params, invalid params → `-32602`, repeated and concurrent requests each reflect current fake state and leave stdout JSON-RPC only)

### Implementation for User Story 1

- [X] T011 [US1] Implement `check_credential(request, factory)` in `src/archon_copilot/credentials.py` per data-model.md: read `get_auth_status()` then `list_models()`, map to `ProviderCheckCredentialResponse` using generated models from `src/archon_copilot/contract_models.py`; `source` is `native` (or `archon` when a host-held credential was used)
- [X] T012 [US1] Route `_archon/check_credential` in `src/archon_copilot/dispatch.py` `Dispatcher._handle_request`: validate params with `ProviderCheckCredentialRequest` (strict, `-32602` on failure) and serialize the generated response model; inject the factory into `Dispatcher` with a default real-SDK factory in `src/archon_copilot/server.py`
- [X] T013 [US1] Run `.\.venv\Scripts\python.exe -m pytest tests -k "check_credential or classification"` and make T005/T009/T010 pass

**Checkpoint**: US1 independently functional.

---

## Phase 4: User Story 2 - Archon lists available models (P1)

**Goal**: `_archon/list_models` returns models or the correct non-model state.

**Independent Test**: Dispatch `_archon/list_models` against the fake client in each state.

### Tests for User Story 2

- [X] T014 [P] [US2] Write failing unit tests in `tests/unit/test_models.py` for the R6 mapping (`id`→`id`, `name`→`label`, `supported_reasoning_efforts`→`reasoningLevels` omitted when `None`, disabled-policy models excluded) and for results: models, empty list → `models` with `[]`, unauthenticated → `not_connected`, `JsonRpcError.code == -32601` → `unsupported`, transient exception → `failed` with non-empty credential-free `reason`, never `not_connected`
- [X] T015 [P] [US2] Write failing integration tests in `tests/integration/test_list_models.py` for `_archon/list_models` with `{ "scope": "user" }`, missing `scope` → `-32602`, and the returned list equals the fake runtime's enabled list (SC-002)

### Implementation for User Story 2

- [X] T016 [P] [US2] Create `src/archon_copilot/models.py` with `to_model(info)` mapping SDK `ModelInfo` → generated `Model1` and `list_models(request, factory)` returning `ProviderListModelsResponse` per data-model.md
- [X] T017 [US2] Route `_archon/list_models` in `src/archon_copilot/dispatch.py`: validate with `ProviderListModelsRequest` (`-32602` on failure), honour `assistantConfig.cliPath`, pass optional `userCredentials` token only as in-memory `github_token`
- [X] T018 [US2] Run `.\.venv\Scripts\python.exe -m pytest tests -k "models"` and make T014/T015 pass

**Checkpoint**: US1 and US2 both work independently.

---

## Phase 5: User Story 3 - Ready from the install environment alone (P2)

**Goal**: Descriptor declares a static credential spec listing the SDK token env vars.

**Independent Test**: Validate the descriptor against the contract schema.

- [X] T019 [P] [US3] Update `tests/unit/test_descriptor.py` (failing first): `credentials.kind == "static"`, exactly one spec with `vendor` `github-copilot`, `displayName` `GitHub Copilot`, `kinds` `[ "subscription", "ambient" ]`, `envVars` exactly `[ "COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN" ]` (non-empty entries), validating via `tests/schema_helpers.py`; capabilities unchanged
- [X] T020 [US3] Replace `specs: []` in `src/archon_copilot/descriptor.py` with the static credential spec per data-model.md; keep capabilities unchanged
- [X] T021 [US3] Verify `tests/integration/test_initialize.py` still passes with the new descriptor

**Checkpoint**: Descriptor validates against the pinned schema.

---

## Phase 6: User Story 4 - Credentials never handled unsafely (P1)

**Goal**: No credential value is stored, refreshed, or leaked; host-held credentials come from the host.

**Independent Test**: Run all flows with a sentinel token while capturing env, logs and stderr.

- [X] T022 [P] [US4] Write failing tests in `tests/unit/test_no_credential_leak.py` and `tests/integration/test_no_credential_leak.py`: supply a sentinel token via `userCredentials` and the fake factory; run check and list flows including failures; assert the sentinel is absent from `os.environ`, captured logs, stderr, stdout responses, and `evidence`/`reason`; assert it reaches the fake client only as `github_token` and is not retained after the request
- [X] T023 [US4] Audit `src/archon_copilot/credentials.py`, `src/archon_copilot/models.py`, `src/archon_copilot/dispatch.py` so no request params containing credentials are logged (check `src/archon_copilot/logging.py` usage) and no refresh/persist logic exists; fix any leak found
- [X] T024 [US4] Implement a minimal `HostRequester` in `src/archon_copilot/server.py`/`src/archon_copilot/dispatch.py` for provider→host `_archon/current_credential` with request-id correlation through the single writer, only if the conformance cases require it (R8 open item); otherwise document in a code comment that only the `userCredentials` path is wired. Rejected/expired host credential → failure status, no refresh
- [X] T025 [US4] Add tests for a rejected host-held credential reporting `unusable`/`check_failed` (not refreshed) in `tests/unit/test_check_credential.py`

**Checkpoint**: Sentinel never leaks.

---

## Phase 7: User Story 5 - Operator points at a specific Copilot CLI (P3)

**Goal**: `cliPath` is honoured by checks and model listing.

**Independent Test**: Configure `cliPath` and assert the factory received it.

- [X] T026 [P] [US5] Write failing tests in `tests/unit/test_cli_path.py`: `assistantConfig.cliPath` reaches the fake factory for both `check_credential` and `list_models`; default connection when absent; a factory raising `OSError` (missing CLI) → `check_failed` / `failed`, never `not_connected`, with nothing on stdout
- [X] T027 [US5] Wire `assistantConfig.cliPath` from both request models into `build_client` in `src/archon_copilot/credentials.py` and `src/archon_copilot/models.py`; make T026 pass

**Checkpoint**: All stories functional.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T028 [P] Add `conformance/credentials.test.ts` running the Archon credential conformance cases against the built executable (reuse `conformance/setup.ts`; see spec 001 quickstart)
- [X] T029 [P] Add a timeout test in `tests/unit/test_check_credential.py`: a fake `start()` that hangs yields `check_failed` within the 10 s bound (SC-006), and `stop()` is always called
- [X] T030 [P] Update `README.md` with the credential spec, supported token env vars, `cliPath`, and the two new methods
- [X] T031 Run `.\.venv\Scripts\python.exe -m pytest tests -k "credential or models or descriptor"`, then `.\.venv\Scripts\prek.exe run --all-files` and fix every failure (scope any `ruff check --fix` to `src tests scripts`)
- [X] T032 Run the manual smoke steps in `specs/002-credentials-models/quickstart.md` against a real CLI where available

---

## Dependencies & Execution Order

- Setup (Phase 1) → Foundational (Phase 2) → user stories → Polish.
- US1, US2, US3 can proceed in parallel after Phase 2; US1 and US2 both edit `src/archon_copilot/dispatch.py`, so serialize T012 and T017.
- US4 (T022–T025) depends on US1 and US2 implementations. US5 (T027) depends on US1 and US2.
- Within each story: tests first (must fail) → implementation → verification.

## Parallel Example

```text
After Phase 2:
  Task: T009 tests/unit/test_check_credential.py
  Task: T014 tests/unit/test_models.py
  Task: T019 tests/unit/test_descriptor.py
  Task: T016 src/archon_copilot/models.py
```

## Implementation Strategy

- **MVP**: Phases 1–3 (US1) plus the leak test (T022), since US1 and US4 are both P1 and release-blocking.
- **Incremental**: add US2, then US3, US4, US5, then Polish; run `prek` after each story.
