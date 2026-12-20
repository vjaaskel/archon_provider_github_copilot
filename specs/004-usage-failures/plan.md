# Implementation Plan: Token Usage and Typed Failures

**Branch**: `004-usage-failures` | **Date**: 2026-12-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/004-usage-failures/spec.md`

## Summary

Every turn's `result` chunk carries `tokens` summed over all `assistant.usage` events of the turn
(never `cost`), and every failed turn's `result` carries `isError` plus a contract `failure`
(`class`, optional `retryAfterMs`, `evidence`). A new pure module `failures.py` classifies
`session.error` structured fields (`error_type`, `error_code`, `status_code`) into the contract's
`Class` enum; a new `UsageTotals` accumulator lives on `Turn`. A stream that ends without
`session.idle` or an error is reported as a transient failure. Message text is never read.

## Technical Context

**Language/Version**: Python, minimum 3.11 (constitution); local 3.14.

**Primary Dependencies**: `pydantic` v2; `github-copilot-sdk` 1.0.35 (pinned).

**Storage**: N/A (per-turn in-memory state).

**Testing**: `pytest`, `pytest-asyncio`; recorded `session.error` / `assistant.usage` events replayed
through the fake session in `tests/fakes.py`; Archon conformance cases for failures.

**Target Platform**: Windows and Linux, stdio child process of Archon.

**Project Type**: CLI / stdio protocol plugin (single project).

**Performance Goals**: N/A beyond O(1) work per event.

**Constraints**: failures from structured fields only; no credentials or prompt text in `evidence`,
logs or results; exactly one `result` per turn; no retries in the provider.

**Scale/Scope**: one accumulator and one classifier per turn.

## Constitution Check

*GATE: passed before Phase 0; re-checked after Phase 1.*

| Principle | Status |
| --- | --- |
| I Contract Fidelity | Pass: failure classes come from generated `Class`; spec working names are superseded by the contract (FR-013). Request-too-large and stream-ended have no contract class, so they map onto existing ones (research D3). |
| II Honest Capabilities | Pass: `costReporting` and `costControl` stay `false`; no `cost` is set. The pinned contract has no token-reporting flag (research D6). |
| III Protocol Hygiene | Pass: classification reads `errorType`/`errorCode`/`statusCode` only; `evidence` is built from those fields, never `message`. |
| IV Turn Lifecycle | Pass: failed turns still close open tools as `failed`, emit one `result`; `settled` rules unchanged. |
| V Secure by Default | Pass: no new permissions surface. |
| VI Test-First | Pass: failing replay tests precede each class and the usage sum. |

No violations; Complexity Tracking not needed.

## Project Structure

### Documentation (this feature)

```text
specs/004-usage-failures/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── usage-failures.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/archon_copilot/
├── failures.py          # new: pure classify_error(data) -> ProviderFailure
├── usage.py             # new: UsageTotals accumulator -> TokenUsage
├── events.py            # add Kind.USAGE ("assistant.usage")
├── turn.py              # hold UsageTotals and failure; build_result adds tokens/failure
├── sessions.py          # _drive: stream-ended and send() failures -> typed failure
└── descriptor.py        # unchanged flags (verify only)
tests/
├── unit/                # test_failures.py, test_usage.py, test_turn.py additions
├── integration/         # test_errors.py / test_prompt_turn.py additions via fake session
└── fakes.py             # event builders for usage and error
```

**Structure Decision**: single project; classification and usage accumulation are pure modules,
separate from `Turn` and I/O, so recorded events replay deterministically.

## Complexity Tracking

No constitution violations.
