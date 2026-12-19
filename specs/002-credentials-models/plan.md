# Implementation Plan: Credentials and Model Listing

**Branch**: `002-credentials-models` | **Date**: 2026-12-19 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-credentials-models/spec.md`

## Summary

Replace the empty credential spec with a static one listing `COPILOT_GITHUB_TOKEN`,
`GH_TOKEN` and `GITHUB_TOKEN`, and add `_archon/check_credential` and `_archon/list_models`
handlers. Each request creates a short-lived `CopilotClient` (honouring `cliPath`), reads
`get_auth_status()` and `list_models()`, and maps structured SDK signals
(`isAuthenticated`, `ModelPolicy.state`, exception type, `JsonRpcError.code`) to the generated
contract response models. Credentials are never stored, logged or put in the environment.

## Technical Context

**Language/Version**: Python, minimum 3.11 (constitution); local 3.14.

**Primary Dependencies**: `pydantic` v2; `github-copilot-sdk` 1.0.35 (pinned).

**Storage**: N/A

**Testing**: `pytest`, `pytest-asyncio`; fake Copilot client; Bun conformance harness.

**Target Platform**: Windows and Linux, stdio child process of Archon.

**Project Type**: CLI / stdio protocol plugin (single project).

**Performance Goals**: each check completes within a 10 s internal timeout, below Archon's.

**Constraints**: stdout only JSON-RPC; no credentials in env/logs/stderr; classification from
structured fields only.

**Scale/Scope**: two request methods, one descriptor change; no sessions or `diagnose`.

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status |
| --- | --- |
| I Contract Fidelity | Pass: responses use generated models; no hand-edited schema. |
| II Honest Capabilities | Pass: capabilities unchanged. |
| III Protocol Hygiene | Pass: single writer; failures from structured fields; unknown params `-32602`. |
| IV Turn Lifecycle | N/A: no turns. |
| V Secure by Default | Pass: token passed only to the SDK client in-memory; host credential via `_archon/current_credential`. |
| VI Test-First | Pass: fake-client tests written first for every branch. |

No violations; Complexity Tracking not needed.

## Project Structure

### Documentation (this feature)

```text
specs/002-credentials-models/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── credentials-models.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/archon_copilot/
├── descriptor.py        # static credential spec
├── dispatch.py          # route the two new methods
├── credentials.py       # new: client factory, probing, failure classification
└── models.py            # new: ModelInfo → Model1 mapping, list result
tests/
├── unit/                # classification, mapping, descriptor, no-leak
└── integration/         # dispatcher + subprocess flows with a fake client
```

**Structure Decision**: single project; two new focused modules behind a small
`CopilotClientFactory` protocol so tests inject a fake client.

## Complexity Tracking

No constitution violations.
