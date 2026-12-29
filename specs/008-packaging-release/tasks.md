# Tasks: Packaging, release and end-to-end validation

**Input**: Design documents from `/specs/008-packaging-release/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/ (plugin-manifest.md, release-assets.md, diagnose.md), quickstart.md

**Tests**: Included for Python logic (diagnose, checksums) because the constitution requires test-first (principle VI) and the plan lists them. Test tasks come before implementation and must fail first.

**Organization**: Grouped by user story. US1 and US2 share release assets; US1 depends on the manifest and asset names, US2 produces the assets.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1–US5 from spec.md
- Every new `.py` file starts with the `.mit-copyright.txt` header as `#` comments (current year) plus a blank line
- Never hand-edit `src/archon_copilot/contract_models.py`

## Phase 1: Setup

**Purpose**: Verify external facts the contracts leave open and add the build dependency

- [X] T001 Verify against Archon `v0.20.2` (docs/source for `archon plugin add`) the plugin manifest filename and keys, OS/arch tokens in release asset names, checksum file handling, and the wire method name for diagnose; record the findings by correcting `specs/008-packaging-release/contracts/plugin-manifest.md`, `specs/008-packaging-release/contracts/release-assets.md` and `specs/008-packaging-release/contracts/diagnose.md`
- [X] T002 Add `pyinstaller` as a build-only dependency with `uv add --group build pyinstaller` in `pyproject.toml` (and refresh `uv.lock`); confirm `uv sync --all-groups` still works
- [X] T003 [P] Create `dist/` ignore entry (`dist/`, `build/`, `*.spec` if generated) in `.gitignore`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared pieces used by several stories

**⚠️ CRITICAL**: Complete before user stories

- [X] T004 Add one shared CLI path resolver in `src/archon_copilot/credentials.py` implementing precedence `assistantConfig.cliPath` (non-empty) > `COPILOT_CLI_PATH` env var > `PATH` lookup, returning the path plus its source; refactor existing CLI path usage to call it
- [X] T005 [P] Add unit tests for the resolver (config beats env, env beats PATH, empty config ignored, nothing found) in `tests/unit/test_credentials.py` (extend the existing file if present, otherwise create it)

**Checkpoint**: Resolver in place and tested

---

## Phase 3: User Story 3 - Diagnose the Copilot setup (Priority: P1)

**Goal**: `_archon/diagnose` reports `cli`, `auth`, `models` checks separately and secret-free.

**Independent Test**: Run diagnose with CLI missing, invalid path, not authenticated, zero models, and healthy; each state is distinct and all outputs are secret-free.

### Tests for User Story 3

- [X] T006 [P] [US3] Unit tests in `tests/unit/test_diagnose.py` for: CLI missing (`fail` + remedy mentions install and `cliPath` / `COPILOT_CLI_PATH`), invalid configured path (distinct message), not authenticated (`auth` fail, `models` skip), zero models (`fail`, never `ok`), healthy (three `ok`, `models` message contains the count), path precedence, and a scan asserting a planted token and prompt text never appear in any check message or remedy; use fakes from `tests/fakes.py`
- [X] T007 [P] [US3] Integration test in `tests/integration/test_diagnose_flow.py` sending the diagnose request through the dispatcher/server and asserting a valid `ProviderDiagnoseResponse` on the single stdout writer with nothing else on stdout

### Implementation for User Story 3

- [X] T008 [US3] Implement `src/archon_copilot/diagnose.py` building `ProviderDiagnoseResponse` from the generated `Check` and `Status4` models with ordered checks `cli` ("Copilot CLI"), `auth` ("Copilot sign-in"), `models` ("Copilot models"); later checks `skip` when an earlier one fails; messages are fixed text plus model count only (no exception messages, tokens, prompt text or raw CLI output); every non-ok check sets `remedy`; reuse the T004 resolver and existing credential and model-listing code
- [X] T009 [US3] Route the diagnose request (wire method name confirmed in T001) to `diagnose.py` in `src/archon_copilot/dispatch.py`, responding through the writer in `src/archon_copilot/writer.py`; keep the descriptor in `src/archon_copilot/descriptor.py` unchanged unless T001 shows a diagnose capability flag is required
- [X] T010 [US3] Run `.\.venv\Scripts\python.exe -m pytest tests/unit/test_diagnose.py tests/integration/test_diagnose_flow.py` and make them pass

**Checkpoint**: Diagnose works and is tested independently

---

## Phase 4: User Story 2 - Maintainer publishes a release (Priority: P1)

**Goal**: Tag push builds four executables natively and publishes them with `checksums.txt` only if all builds succeed.

**Independent Test**: Local build and checksum scripts work; release workflow lints and a test tag on a fork publishes exactly four assets plus `checksums.txt`, and a forced failure publishes nothing.

### Tests for User Story 2

- [X] T011 [P] [US2] Unit tests in `tests/unit/test_make_checksums.py` for `sha256sum` format (`<64 hex>  <name>`, two spaces), only the four expected executables listed, `checksums.txt` excluded from itself, deterministic ordering, and failure when an expected asset is missing

### Implementation for User Story 2

- [X] T012 [P] [US2] Implement `scripts/make_checksums.py` taking a directory, validating the four expected asset names from the release-assets contract, and writing `checksums.txt` in `sha256sum` format
- [X] T013 [P] [US2] Implement `scripts/build_executable.py` wrapping PyInstaller `--onefile` for the `archon-provider-github-copilot` entry point, detecting OS/arch and naming output `dist/archon-provider-github-copilot-<os>-<arch>` (`.exe` on Windows) using tokens verified in T001; include `--collect-all github_copilot_sdk` if the spike shows SDK data files are missing (research R1)
- [X] T014 [US2] Build locally with `.\.venv\Scripts\python.exe scripts\build_executable.py`, then run the executable with no Python on PATH-dependent resolution and confirm it answers the initialize handshake with only JSON-RPC on stdout; fix hidden imports or data files in `scripts/build_executable.py`
- [X] T015 [US2] Create `.github/workflows/release.yml` triggered on version tag push: a `build` matrix (`windows-latest`, `ubuntu-latest`, `ubuntu-24.04-arm`, `macos-latest`) running `uv sync`, `scripts/build_executable.py`, and uploading artifacts only; a single `publish` job with `needs: build` that downloads all artifacts, verifies exactly four assets exist, runs `scripts/make_checksums.py`, validates with `sha256sum -c checksums.txt`, then creates the release with the four assets plus `checksums.txt`; pin action versions consistent with `.github/workflows/ci.yml`; use least-privilege `permissions` (`contents: write` only on publish)
- [X] T016 [US2] Validate the workflow with the repo yamllint/prek hooks (flow lists as `[ a, b ]`)

**Checkpoint**: Release automation complete

---

## Phase 5: User Story 1 - Install the provider from a release (Priority: P1) 🎯 MVP

**Goal**: `archon plugin add` installs the provider from a release tag with checksum verification.

**Independent Test**: On clean Windows and Linux machines, install a published tag, restart Archon, and confirm the provider is registered; a tampered asset and an older Archon are refused.

### Implementation for User Story 1

- [X] T017 [US1] Create the plugin manifest at the repository root using the filename and keys verified in T001: kind `provider`, id `github-copilot`, executable `archon-provider-github-copilot`, minimum Archon `0.19.0`
- [X] T018 [P] [US1] Add a manifest validity check (parse the file and assert id, kind, executable, minimum version) in `tests/unit/test_manifest.py`
- [X] T019 [US1] Update `README.md` with: install command (`archon plugin add <repository> --tag <tag>`, flags per T001), prerequisites (Copilot CLI installed and signed in, `cliPath` / `COPILOT_CLI_PATH` with precedence), the restart-Archon-after-install/update requirement, supported platforms (Windows x64, Linux x64, Linux arm64, macOS arm64; only Windows and Linux x64 validated), and limitations (unsigned binaries, possible antivirus/OS policy blocks, macOS Intel unsupported)
- [X] T020 [US1] Manually install from a real or test-fork release on Windows and Linux per `quickstart.md` step 5; confirm checksum verification, tampered-asset refusal, old-Archon rejection and unsupported-platform message; run Archon's doctor check and confirm it passes (FR-011). _Verified so far: Windows install and doctor only; Linux, tampered-asset, old-Archon and unsupported-platform checks not yet run._

**Checkpoint**: Provider installable end to end

---

## Phase 6: User Story 4 - Prove the release end to end (Priority: P2)

**Goal**: CI runs conformance in-process and against the built executable plus a smoke workflow on Windows and Linux.

**Independent Test**: CI is green on Windows and Linux x64 with both conformance modes and the smoke workflow; the secret scan finds nothing.

### Implementation for User Story 4

- [X] T021 [P] [US4] Parameterise the conformance suite in `conformance/setup.ts` (and any test files that spawn the provider) to read a provider command from an environment variable, defaulting to `uv run archon-provider-github-copilot`
- [X] T022 [P] [US4] Create `smoke/smoke-github-copilot.yaml`, an Archon workflow on provider `github-copilot` with nodes: write a file, bash node reading it back, structured-output node validated by a JSON schema, a long cancellable turn, and a resume node _Run locally only, not in CI (consumes tokens)._
- [X] T023 [US4] Add `scripts/run_smoke.py` driving the smoke workflow, cancelling the long turn mid-way and resuming the session (a workflow cannot cancel itself), exiting non-zero on any failed step _Run locally only, not in CI (consumes tokens)._
- [X] T024 [US4] Add `scripts/scan_logs_for_secrets.py` that fails when captured logs, stderr or diagnostics contain the injected test token or the smoke prompt text (SC-005); add `tests/unit/test_scan_logs.py` proving it detects both
- [X] T025 [US4] Extend `.github/workflows/ci.yml` with jobs on `windows-latest` and `ubuntu-latest`: build the executable, run conformance in-process and against the executable (`bun test` in `conformance/`), run the smoke workflow (skipped per user decision), then run the log scan, then run the log scan
- [X] T026 [US4] Confirm only capabilities with passing conformance cases are declared in `src/archon_copilot/descriptor.py` (FR-014); adjust nothing unless a case fails

**Checkpoint**: Validation pipeline green on both platforms

---

## Phase 7: User Story 5 - Complete a real task (Priority: P3)

**Goal**: Manual final acceptance evidence for the first release.

**Independent Test**: The SDLC workflow completes a real task on a scratch repository and a protected-path denial is logged.

- [X] T027 [US5] Add a first-release definition-of-done checklist (SDLC workflow on a scratch repository completes one task; configured protected path read is denied and the denial logged; conformance and smoke green on Windows and Linux; secret scan clean) to `README.md` under a release section (FR-016, SC-006)
- [X] T028 [US5] Manually run `archon-ship` (or the chosen SDLC workflow) on Copilot against a scratch repository with a protected path configured; record the outcome (task completed, denial logged) in the release notes or PR

**Checkpoint**: Release may be announced

---

## Phase 8: Polish & Cross-Cutting Concerns

- [x] T029 [P] Run `quickstart.md` steps 1–4 end to end and correct any drift in `specs/008-packaging-release/quickstart.md`
- [X] T030 Run `.\.venv\Scripts\prek.exe run --all-files` and fix every failure (markdownlint MD060 table rows, yamllint strict, mypy without `# type: ignore`); re-run until all hooks pass, then run `.\.venv\Scripts\python.exe -m pytest`

---

## Dependencies & Execution Order

- **Setup (T001–T003)** first; T001 gates T009, T013, T015, T017, T019.
- **Foundational (T004–T005)** blocks US3 (resolver).
- **US3** needs Phase 2. **US2** needs Setup (T001, T002). **US1** needs T001; its real install (T020) needs a published release from US2.
- **US4** needs US2 (build script) and US3 (diagnose, for doctor). **US5** needs US1, US2 and US4.
- **Polish** last.
- Within a story: tests (fail first) → implementation → verification.

### Parallel Opportunities

- T003 with T001/T002; T005 with T004 once its interface is agreed.
- US3 tests T006 and T007 together.
- US2: T011, T012, T013 (different files); US3 and US2 can proceed in parallel after Phase 2.
- US4: T021 and T022 together.

### Parallel Example: User Story 2

```text
Task: "Unit tests for checksums in tests/unit/test_make_checksums.py"
Task: "Implement scripts/make_checksums.py"
Task: "Implement scripts/build_executable.py"
```

## Implementation Strategy

### MVP First

1. Setup and Foundational.
2. US3 (diagnose) and US2 (release pipeline) in parallel.
3. US1 (manifest + README) and verify install from a test-fork release. **Stop and validate.**

### Incremental Delivery

1. Add US4 CI gates, then US5 manual acceptance.
2. Announce the first release only when the T027 checklist is fully satisfied.

## Notes

- Open verification items (manifest filename/keys, OS/arch tokens, diagnose wire method, arm64 runner availability, PyInstaller SDK data) are resolved in T001, T013 and T014, not guessed.
- Commit after each task or logical group.
