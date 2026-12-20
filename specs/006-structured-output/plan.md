# Implementation Plan: Structured output

**Branch**: `006-structured-output` | **Date**: 2026-12-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/006-structured-output/spec.md`

## Summary

A session created with `outputFormat` (`{type: "json_schema", schema}`, contract protocol 8) remembers the schema.
Every prompt of that session passes it to Copilot through `session.send(prompt, response_schema=schema)`. When the
turn ends without another failure, the accumulated text must be exactly one JSON value that validates against the
schema (`jsonschema`, local, mandatory). Success puts the parsed value in the result's `structuredOutput`; any
mismatch yields `isError: true`, `failure.class = "schema_unmet"` and no `structuredOutput`, with usage kept and no
retry. An invalid schema fails the turn before anything is sent. The descriptor already declares
`structuredOutput: "best-effort"` and omits `structuredOutputCorrection` (= none); both are locked by tests.

## Technical Context

**Language/Version**: Python, minimum 3.11 (constitution); local 3.14.

**Primary Dependencies**: `pydantic` v2; `github-copilot-sdk` 1.0.35 (pinned); new runtime dependency `jsonschema`
(currently dev-only at 4.26.0, moved with `uv add`).

**Storage**: N/A.

**Testing**: `pytest`, `pytest-asyncio`; fake session in `tests/fakes.py` extended to record `response_schema`;
unit tests for the validator and `Turn.build_result`; integration tests over the stdio harness; Archon conformance
structured-output cases.

**Target Platform**: Windows and Linux, stdio child process of Archon.

**Project Type**: CLI / stdio protocol plugin (single project).

**Performance Goals**: one parse plus one schema check per turn, off the event loop (research D5).

**Constraints**: no prompt text, response text or credentials in failure evidence, logs or stdout; failures keyed by
contract class, never message text; `contract_models.py` not hand-edited.

**Scale/Scope**: new `structured.py`; touches `sessions.py`, `turn.py`, `credentials.py`, `pyproject.toml`/`uv.lock`,
`tests/fakes.py`, `tests/unit/test_descriptor.py`.

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status |
| --- | --- |
| I Contract Fidelity | Pass. `outputFormat`, `structuredOutput` and `schema_unmet` come from the generated models; no hand edits. |
| II Honest Capabilities | Pass. Stays `best-effort`; correction stays absent; tests lock both. |
| III Protocol Hygiene | Pass. Failure mapped from validation outcome, not message text; evidence is a fixed token set; nothing printed. |
| IV Turn Lifecycle | Pass. Validation runs in the existing result path after tool calls close; cancellation skips it. |
| V Secure by Default | Pass. No new credential or permission surface. |
| VI Test-First | Pass. Tasks write failing tests first; fake session replays event streams. |
| Tech constraints | Pass. Python 3.11-compatible; dependency added with `uv add` and pinned in `uv.lock`; header on new file. |

No violations; Complexity Tracking not needed.

## Project Structure

### Documentation (this feature)

```text
specs/006-structured-output/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── structured-output.md
├── checklists/requirements.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/archon_copilot/
├── structured.py        # new: schema check, strict JSON parse, validation, failure builder
├── sessions.py          # keep outputFormat on SessionRecord; pass response_schema; validate before result
├── turn.py              # build_result accepts a validated value or a schema_unmet failure
└── credentials.py       # SessionLike.send gains response_schema keyword
tests/
├── fakes.py
├── unit/test_structured.py
├── unit/test_turn.py
├── unit/test_descriptor.py
└── integration/test_structured_output.py
```

**Structure Decision**: single project; the logic lives in one small new module so `sessions.py` only orchestrates.
