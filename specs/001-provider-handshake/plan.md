# Implementation Plan: Provider Handshake and Wire Protocol

**Branch**: `001-provider-handshake` | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-provider-handshake/spec.md`

## Summary

Build the stdio JSON-RPC foundation of the `github-copilot` Archon provider plugin: a
hand-written asyncio newline-delimited JSON-RPC loop with a single serialized stdout
writer, an `initialize` handler returning the descriptor in
`agentCapabilities._meta.archon`, strict request validation (`-32601`, `-32602`,
parse/oversize errors), `_archon/log` notifications, and prompt exit on stdin EOF.
Message shapes come from Pydantic models generated from the Archon contract schema pinned
at release tag `v0.20.2` (protocol 8). A Bun conformance harness runs against the built
executable.

## Technical Context

**Language/Version**: Python, minimum 3.11 per the constitution (CI on 3.11; local 3.14). Requires lowering `requires-python` and the ruff/mypy targets from 3.14 to 3.11 (see Complexity Tracking).

**Primary Dependencies**: `pydantic` v2 (runtime); `datamodel-code-generator` (dev, regeneration only); `github-copilot-sdk` (pinned, declared but not exercised); `jsonschema` (dev/test).

**Storage**: N/A

**Testing**: `pytest`, `pytest-asyncio`; subprocess tests against the real console script; Bun conformance harness (`@archon/provider-contract/conformance`, `connectProvider`) in `conformance/`.

**Target Platform**: Windows (primary) and Linux; child process of Archon over stdio.

**Project Type**: CLI / stdio protocol plugin (single project).

**Performance Goals**: exit within 2 s of stdin EOF; handle lines up to 16 MiB.

**Constraints**: stdout carries only JSON-RPC; no `print()`; no credentials or prompt text in logs; max line 16 MiB (excl. newline); only minimal capabilities declared.

**Scale/Scope**: one `initialize` handshake, error handling, logging; no sessions or prompts.

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status | Notes |
| --- | --- | --- |
| I Contract Fidelity | PASS | Schema pinned at tag `v0.20.2`, models generated and committed, regeneration command, never from `dev`. |
| II Honest Capabilities | PASS | Minimal capabilities only. |
| III Protocol Hygiene | PASS | Single writer, ruff `T20` bans `print`, logs via `_archon/log`/stderr, `-32601`/`-32602`/ignore notifications. |
| IV Turn Lifecycle | N/A | No turns; exit on stdin EOF is implemented. |
| V Secure by Default | N/A | No tools or credentials in this feature. |
| VI Test-First | PASS | Tests precede implementation in task order; conformance against the built executable; Windows and Linux. |
| Technical Constraints | CONFLICT, justified | `pyproject.toml` says `>=3.14`; constitution says minimum 3.11. Resolved by aligning the repo to 3.11 (Complexity Tracking). |

## Project Structure

### Documentation (this feature)

```text
specs/001-provider-handshake/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── stdio-jsonrpc.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/archon_copilot/
├── __init__.py          # main() entry point
├── contract_models.py   # GENERATED from pinned schema, committed, never hand-edited
├── framing.py           # bounded line reader (16 MiB, split UTF-8, blank lines)
├── writer.py            # single serialized, flushed stdout writer
├── dispatch.py          # method routing, -32601 / -32602 / parse errors
├── descriptor.py        # provider descriptor + initialize response
├── logging.py           # _archon/log emitter with enum bindings
└── server.py            # asyncio loop, EOF shutdown

contract/
├── provider-contract.schema.json   # pinned schema copy at v0.20.2
└── PIN.md                          # tag, protocol number, source URL

conformance/             # Bun project using @archon/provider-contract/conformance
tests/
├── unit/                # framing, writer, dispatch, descriptor (jsonschema)
└── integration/         # subprocess: stdout purity, EOF exit time, errors
```

**Structure Decision**: Single `src/` layout project; the module split keeps framing,
writer and dispatch independently testable. The console script
`archon-provider-github-copilot` is added beside the existing `archon-copilot` entry
(FR-001). The package name stays `archon_copilot` (spec assumption).

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Lowering `requires-python`/tooling targets to 3.11 | Constitution mandates 3.11 minimum and CI on 3.11 | Keeping 3.14 contradicts the constitution; amending it is a separate governance step. Confirm with the maintainer before tasks. |
| Bun/TypeScript conformance project in a Python repo | Only the official harness exercises the real host contract (FR-014) | A Python-only re-implementation would not prove compatibility with Archon. |
