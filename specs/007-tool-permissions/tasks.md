---

description: "Task list for tool permissions and protected paths"
---

# Tasks: Tool permissions and protected paths

**Input**: Design documents from `/specs/007-tool-permissions/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/tool-permissions.md, quickstart.md

**Tests**: Included. The constitution (Principle VI, Test-First) and plan require failing tests before implementation.

**Organization**: Grouped by user story. Windows is the primary platform; symlink tests skip when privilege is missing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story the task belongs to (US1..US4)
- Every new `.py` file starts with the `#` copyright header from `.mit-copyright.txt` (current year) and a blank line.
- Use `.\.venv\Scripts\python.exe` and `.\.venv\Scripts\prek.exe`; never edit `contract_models.py`.

## Phase 1: Setup

**Purpose**: Confirm baseline before changes.

- [X] T001 Run `uv sync --all-groups` and `.\.venv\Scripts\python.exe -m pytest` to confirm a green baseline; read current `src/archon_copilot/permissions.py`, `src/archon_copilot/sessions.py` and `tests/fakes.py` to learn existing handler and fake-session shapes

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared pieces every story depends on: glob matching, decision types, logging event, config reader, fake client.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 [P] Write failing unit tests in `tests/unit/test_protected.py` for `ProtectedPatterns`: `**` spans directories, `*`/`?` stay in one segment, `[...]` classes, `\` and `/` separators equivalent, case-insensitive only when `os.name == "nt"`, first match wins, `match(candidate)` returns the pattern text or `None`, and `ProtectedPatternError` for non-string, empty, NUL-containing or uncompilable patterns
- [X] T003 [P] Write failing test in `tests/unit/test_logging.py` that `LogEmitter` emits a `LogEvent.TOOL_DENIED` entry validating against `ProviderLogNotification` with `level` `warn`, `msg` "Denied a tool call", and bindings `event`=`tool_denied`, `tool`, `reason`, and `pattern` only when present
- [X] T004 [P] Add `read_config_list(node_config, assistant_config, key) -> list[str]` next to `read_config_str` in `src/archon_copilot/credentials.py` (node config first, then assistant config, default empty list; non-list value yields an error the caller maps to invalid params)
- [X] T005 [P] Create `src/archon_copilot/protected.py` with glob-to-regex translation, `ProtectedPatternError`, and `ProtectedPatterns` (`parse(list)` validating "each item must be a non-empty string without NUL that compiles", `match(candidate) -> str | None`, order preserved, Python 3.11 compatible: no `PurePath.full_match`); make T002 pass
- [X] T006 Add `LogEvent.TOOL_DENIED` (value `tool_denied`) and a helper to emit the denial entry (level `warn`, static msg "Denied a tool call", bindings `event`, `tool`, `reason`, optional `pattern`) in `src/archon_copilot/logging.py`; make T003 pass
- [X] T007 Extend `tests/fakes.py` so the fake client records the options passed to `create_session`/`resume_session` (including `hooks`, `on_permission_request`, `mcp_servers`) and exposes helpers to invoke the recorded permission handler with a request and the recorded `on_pre_tool_use` hook with `{"toolName", "toolArgs"}`

**Checkpoint**: Foundation ready.

---

## Phase 3: User Story 1 - Keep file access inside the working directory (Priority: P1) 🎯 MVP

**Goal**: File tools inside cwd are allowed; anything resolving outside is denied; denial returns a refusal and the turn continues.

**Independent Test**: Request a read inside and one outside cwd via the fake session; first approved, second rejected.

### Tests for User Story 1 ⚠️ (write first, ensure they FAIL)

- [X] T008 [P] [US1] In `tests/unit/test_permissions.py` add failing `PathPolicy.check_path` cases: inside allowed; relative path resolved against cwd; new not-yet-existing file inside allowed; `..` escape, mixed separators, upper-case variants, other-drive path and UNC path denied as `outside_working_directory`; symlink/junction pointing outside denied (skip when privilege missing)
- [X] T009 [P] [US1] In `tests/unit/test_permissions.py` add failing `check_permission` cases per contract section 3: `read`/`write` inside cwd approved; `shell` with all `possible_paths` inside approved; `url`, `mcp`, `memory`, `hook`, `custom-tool`, unknown kinds and `managed_approval_required` requests denied as `unevaluable`; malformed or unparseable arguments denied as `unevaluable`; deny returns `PermissionDecisionReject` with static feedback and allow returns `PermissionDecisionApproveOnce`
- [X] T010 [P] [US1] Create `tests/integration/test_tool_permissions.py` with a failing test that drives a turn through the stdio harness with one inside-cwd and one outside-cwd tool call: first allowed, second refused, turn completes without hanging (SC-005)

### Implementation for User Story 1

- [X] T011 [US1] Rewrite `src/archon_copilot/permissions.py`: `DenialReason` enum (`outside_working_directory`, `protected_path`, `unevaluable`), `Decision` (`allowed`, `reason`, `pattern`), and `PathPolicy(root, protected)` with `check_path` (resolve relative to cwd, `os.path.realpath`, `os.path.normcase`, parent comparison), `check_args` (rule order `unevaluable` → `protected_path` → `outside_working_directory` → allow, recursive walk with depth limit) and `check_permission` per data-model.md and research D2/D4/D5
- [X] T012 [US1] In `src/archon_copilot/permissions.py` add the `on_permission_request` handler factory returning `PermissionDecisionApproveOnce()` or `PermissionDecisionReject(feedback=<static text per reason>)`, and the `on_pre_tool_use` hook factory returning `None`/`{"permissionDecision": "allow"}` or `{"permissionDecision": "deny", "permissionDecisionReason": <static text>}`; texts never echo arguments
- [X] T013 [US1] In `src/archon_copilot/sessions.py` build a `PathPolicy` from the session working directory and pass `on_permission_request`, `hooks={"on_pre_tool_use": ...}` and `working_directory` on create and resume; make T008-T010 pass

**Checkpoint**: US1 fully functional and testable independently.

---

## Phase 4: User Story 2 - Block protected paths (Priority: P1)

**Goal**: Any tool call whose arguments match a configured `protectedPaths` glob is denied; invalid patterns fail session creation.

**Independent Test**: Configure `inventories/**/hosts*`; read of a matching file denied, non-matching allowed.

### Tests for User Story 2 ⚠️

- [X] T014 [P] [US2] In `tests/unit/test_permissions.py` add failing cases: matching file read denied with `reason=protected_path` and `pattern`; shell `full_command_text` mentioning a matching path denied; token extraction handles quotes and `shlex.split(posix=False)` fallback to whitespace split; non-matching in-cwd call allowed; empty pattern list applies only the directory rule; Windows separator and case variants match; any one of several path arguments protected denies the call; non-string or over-deep arguments denied as `unevaluable`
- [X] T015 [P] [US2] In `tests/integration/test_tool_permissions.py` add failing tests: `protectedPaths` in node config denies a matching call through both hooks; assistant config is used when node config omits it; an invalid pattern makes session creation return invalid params (logging `INVALID_PARAMS`) before any client starts

### Implementation for User Story 2

- [X] T016 [US2] In `src/archon_copilot/permissions.py` implement protected-path matching in `check_args`/`check_permission`: examine every string in `toolArgs`, `full_command_text` and `possible_paths` (whole string plus shell-aware tokens, cwd-relative candidates, absolute patterns against absolute paths) via `ProtectedPatterns.match`
- [X] T017 [US2] In `src/archon_copilot/sessions.py` read `protectedPaths` with `read_config_list`, parse with `ProtectedPatterns.parse` before starting any client, and inject into `PathPolicy`
- [X] T018 [US2] In `src/archon_copilot/dispatch.py` map `ProtectedPatternError` (and a non-list `protectedPaths`) to the existing invalid-params reply and `INVALID_PARAMS` log; make T014-T015 pass

**Checkpoint**: US1 and US2 work independently.

---

## Phase 5: User Story 3 - Audit every denial without leaking secrets (Priority: P1)

**Goal**: Exactly one secret-free `_archon/log` entry per denial, deduplicated across both hooks.

**Independent Test**: Trigger one denial per reason; one log entry each with tool, reason, and pattern when relevant; nothing on stdout.

### Tests for User Story 3 ⚠️

- [X] T019 [P] [US3] In `tests/unit/test_permissions.py` add failing `DenialReporter` cases: `report(tool, decision, call_id)` emits one `TOOL_DENIED` entry; a repeated `call_id` across permission handler and pre-tool-use hook emits once; calls without an id emit once per decision; entries contain no argument values, paths, contents, credentials or prompt text, and `pattern` appears only for `protected_path`
- [X] T020 [P] [US3] In `tests/integration/test_tool_permissions.py` add failing tests that one denial of each reason yields exactly one `tool_denied` log notification validating against `ProviderLogNotification`, and stdout carries only JSON-RPC (extend the purity assertions used in `tests/integration/test_stdout_purity.py`)

### Implementation for User Story 3

- [X] T021 [US3] In `src/archon_copilot/permissions.py` add `DenialReporter(emitter)` holding denied tool-call ids and `async report(tool, decision, call_id)`; call it from both the permission handler and the pre-tool-use hook before returning a refusal
- [X] T022 [US3] In `src/archon_copilot/sessions.py` construct one `DenialReporter` per session from the existing `LogEmitter` and share it by both hooks; make T019-T020 pass

**Checkpoint**: Every denial is audited exactly once.

---

## Phase 6: User Story 4 - Start every session clean of ambient configuration (Priority: P2)

**Goal**: No ambient instructions, skills, file hooks or MCP servers are loaded, on create and resume.

**Independent Test**: Recorded session options contain all ambient-config-off flags.

### Tests for User Story 4 ⚠️

- [X] T023 [P] [US4] In `tests/integration/test_tool_permissions.py` (or `tests/unit/test_permissions.py`) add failing tests using the fake client's recorded options for both create and resume: `enable_config_discovery=False`, `skip_custom_instructions=True`, `enable_skills=False`, `enable_file_hooks=False`, `enable_on_demand_instruction_discovery=False`, `mcp_servers={}`, no `skill_directories`, `working_directory` set

### Implementation for User Story 4

- [X] T024 [US4] In `src/archon_copilot/sessions.py` add the ambient-config-off options (contract section 5) to both `create_session` and `resume_session`; make T023 pass

**Checkpoint**: All four stories independently functional.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T025 [P] Add or confirm a descriptor test in `tests/unit/test_descriptor.py` that capabilities still declare no hooks, MCP, skills or tool allow/deny lists and `protectedPaths` remains in `configSchema` (FR-012); leave `src/archon_copilot/descriptor.py` unchanged
- [X] T026 [P] Update `README.md` stating that the protected-path check inspects tool arguments only, is a tripwire and not a security barrier, and that encrypted content remains the real protection (FR-013); document the `protectedPaths` option; use `| --- | --- |` table separators
- [X] T027 Run the quickstart automated checks: `.\.venv\Scripts\python.exe -m pytest tests\unit\test_protected.py tests\unit\test_permissions.py tests\unit\test_logging.py tests\integration\test_tool_permissions.py`, then the full `pytest`
- [X] T028 Run `.\.venv\Scripts\prek.exe run --all-files`, fix every failure (mypy covers `src` and `tests`; avoid `# type: ignore`) and re-run until all hooks pass
- [ ] T029 Walk through `specs/007-tool-permissions/quickstart.md` sections 2-5 and the manual real-CLI clean-start check

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (1)** → **Foundational (2)** → **User Stories (3-6)** → **Polish (7)**
- US1 builds the core `PathPolicy`, handlers and session wiring; US2, US3 and US4 extend the same files (`permissions.py`, `sessions.py`), so run them sequentially in priority order (US1 → US2 → US3 → US4) to avoid conflicts. Their test tasks are independent and may be written in parallel.
- US4 depends only on Foundational (T007) and `sessions.py` edits after US3.

### Within Each Story

- Tests first and failing, then policy code, then session wiring.

### Parallel Opportunities

- Foundational: T002, T003, T004, T005 touch different files; T005 follows T002 and T006 follows T003 in intent but not in file conflicts.
- Within a story, all `[P]` test tasks (different files or independent test sections) run together.
- T025 and T026 run in parallel.

## Parallel Example: Foundational

```text
Task: "Write failing unit tests in tests/unit/test_protected.py"
Task: "Write failing test in tests/unit/test_logging.py"
Task: "Add read_config_list in src/archon_copilot/credentials.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 and 2, then Phase 3 (US1): directory boundary with default-deny permission kinds.
2. Stop and validate with quickstart section 2.

### Incremental Delivery

1. Add US2 (protected paths) → validate quickstart section 3.
2. Add US3 (audit log) → validate section 4.
3. Add US4 (clean start) → validate section 5.
4. Polish, README, and a green `prek run --all-files`.

## Notes

- Never log argument values, paths, contents, credentials or prompt text; log only through `LogEmitter`; nothing on stdout.
- Failure to evaluate means deny.
- Commit after each task or logical group.
