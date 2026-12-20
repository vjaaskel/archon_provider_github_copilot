# Implementation Plan: Tool permissions and protected paths

**Branch**: `007-tool-permissions` | **Date**: 2026-12-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/007-tool-permissions/spec.md`

## Summary

Replace the conservative read-only handler in `permissions.py` with a real policy shared by two SDK hooks: the
`on_permission_request` handler and a pre-tool-use hook (`hooks={"on_pre_tool_use": ...}`). Both call one pure
`PathPolicy` that normalises paths (relative to cwd, `..`, separators, case on Windows, symlinks via `realpath`),
denies file targets outside the working directory, and denies any tool call whose string arguments match a configured
`protectedPaths` glob. Anything unevaluable or unknown is denied. Each denial emits exactly one secret-free
`_archon/log` entry (deduplicated by tool call id across the two hooks). Sessions are created with config discovery,
custom instructions, skills, file hooks and MCP servers switched off. Invalid patterns are rejected at session
creation. The descriptor capabilities stay unchanged; the README states the tripwire limits.

## Technical Context

**Language/Version**: Python, minimum 3.11 (constitution); local 3.14.

**Primary Dependencies**: `pydantic` v2; `github-copilot-sdk` 1.0.35 (pinned). No new dependencies (glob matching is
a small in-house translation, see research D3).

**Storage**: N/A.

**Testing**: `pytest`, `pytest-asyncio`; fake client in `tests/fakes.py` extended to record session options and to
invoke the permission and pre-tool-use handlers; unit tests for the policy and log emission; integration tests over
the stdio harness; Windows is the primary platform (symlink tests skip when privilege is missing).

**Target Platform**: Windows and Linux, stdio child process of Archon.

**Project Type**: CLI / stdio protocol plugin (single project).

**Performance Goals**: a decision is a few `realpath` calls and regex matches; negligible next to a tool call.

**Constraints**: no prompt text, file contents, argument values or credentials in logs; nothing on stdout; log only
through `LogEmitter`; `contract_models.py` not hand-edited; failure to evaluate means deny.

**Scale/Scope**: touches `permissions.py` (rewritten), `logging.py`, `sessions.py`, `dispatch.py` (config error
mapping), `credentials.py` (list config reader), `tests/fakes.py`, README; new `protected.py` for glob matching.

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status |
| --- | --- |
| I Contract Fidelity | Pass. Log notifications validate against `ProviderLogNotification`; no hand edits to generated models. |
| II Honest Capabilities | Pass. No hooks, MCP, skills or allow/deny-list capability declared (FR-012); tests lock the descriptor. |
| III Protocol Hygiene | Pass. Log via `LogEmitter` only; static messages and enum bindings; no `print`. |
| IV Turn Lifecycle | Pass. A denial returns a refusal so the SDK closes the tool call and the turn continues; no open call is left. |
| V Secure by Default | Pass. Custom permission handler, pre-tool-use hook for protected paths, no ambient config. Docs call it a tripwire. |
| VI Test-First | Pass. Tasks write failing tests first; fake session drives handlers. |
| Tech constraints | Pass. Python 3.11-compatible (no `PurePath.full_match`, which is 3.13+); header on new files. |

No violations; Complexity Tracking not needed.

Post-design re-check: the single shared policy keeps both hooks consistent; no new violations.

## Project Structure

### Documentation (this feature)

```text
specs/007-tool-permissions/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── tool-permissions.md
├── checklists/requirements.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/archon_copilot/
├── protected.py         # new: glob -> regex, ProtectedPatterns (validate, first match for a string)
├── permissions.py       # rewritten: PathPolicy, Decision, permission handler, pre-tool-use hook, DenialReporter
├── logging.py           # new LogEvent value for denials, bindings tool/reason/pattern
├── credentials.py       # read_config_list next to read_config_str
├── sessions.py          # build policy from config, pass handler/hooks and ambient-config-off options
├── dispatch.py          # map invalid pattern configuration error to invalid params
└── descriptor.py        # unchanged (protectedPaths already in configSchema)
tests/
├── fakes.py
├── unit/test_protected.py
├── unit/test_permissions.py
├── unit/test_logging.py
└── integration/test_tool_permissions.py
README.md                # tripwire statement (FR-013)
```

**Structure Decision**: single project; pure policy logic is isolated from SDK types so it can be tested without the SDK.
