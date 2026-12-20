# Research: Token Usage and Typed Failures

All unknowns from the spec are resolved below. Findings come from the generated contract
(`contract_models.py`) and the pinned SDK (`copilot/generated/session_events.py`, 1.0.35).

## D1: Usage source and summing

- **Decision**: Add each `assistant.usage` event (`AssistantUsageData`) to a per-turn
  `UsageTotals`: `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`,
  `reasoning_tokens`; `None` counts as 0. Emit `tokens` = `{input, output, cacheRead, cacheWrite,
  total}` plus a `calls` entry per event (`model`, `input`, `output`, cache fields, `responseId`
  from `api_call_id`).
- **Rationale**: One event per model call, so summing events covers tool loops (FR-001). The SDK's
  `cost` field is ignored (FR-003).
- **Alternatives**: `session.usage_info` totals (session-wide, not per turn); rejected.

## D2: Reasoning tokens

- **Decision**: Track `reasoning_tokens` in `UsageTotals` but do not add them to `output`, and
  emit no separate field. The contract `TokenUsage` has no reasoning field.
- **Rationale**: Reasoning tokens are normally a subset of output tokens; adding them would
  double count. Inventing a field breaks Contract Fidelity.
- **Alternatives**: Add to `output` (double count risk); extra property (schema violation).
- **To verify**: with a recorded reasoning-model usage event, confirm `output_tokens >=
  reasoning_tokens`. If output excludes reasoning, add it to `output` instead.

## D3: Failure class mapping

The contract `Class` enum is: `auth`, `quota_exhausted`, `budget_exceeded`, `misconfigured`,
`rate_limited`, `overloaded`, `transient`, `schema_unmet`, `unknown`. It has no class for
"request too large" or "stream ended without result"; spec names are working names (FR-013).

| Signal (structured) | Contract class | Notes |
| --- | --- | --- |
| error type authentication / code no-account | `auth` | |
| error type quota | `quota_exhausted` | |
| error type rate limit | `rate_limited` | `retryAfterMs` only when valid (D4) |
| error code request-too-large (or HTTP 413) | `unknown` | Not retryable; `evidence` names the code. Revisit if the contract adds a class. |
| session ended / `send()` failed with no error event | `transient` | Evidence `stream_ended_without_result`; engine may retry. |
| configuration / startup errors | `misconfigured` | |
| anything else | `unknown` | |

- **Rationale**: Mapping onto existing classes keeps the output schema-valid. `transient` for a
  dropped stream lets the engine retry; request-too-large must not be retried, so `unknown`.
- **Exact SDK strings**: `SessionErrorData.error_type` and `error_code` are free-form strings;
  the pinned SDK does not enumerate them. The classifier keeps the strings in one constant table
  and the tests record real/captured values. Confirm the real values from a recorded session
  before finalizing the table (task for implementation).
- **Alternatives**: classify by `message` (forbidden, FR-005); HTTP `status_code` as fallback
  (401/403 auth, 429 rate, 413 too large) is allowed because it is a structured field.

## D4: Retry delay

- **Decision**: `SessionErrorData` has no retry-delay field in SDK 1.0.35. Read an optional
  `retry_after_ms` style attribute defensively (`getattr`), accept only a non-negative integer
  within the contract range, and otherwise omit `retryAfterMs`.
- **Rationale**: Satisfies FR-008 and the invalid-delay edge case without guessing a field that
  does not exist.
- **Alternatives**: parse a delay from the message (forbidden).

## D5: Evidence string

- **Decision**: `evidence` (required, min length 1) is built only from structured fields, e.g.
  `errorType=rate_limit;errorCode=...;status=429`, with absent parts omitted and a fallback of
  `errorType=unknown`.
- **Rationale**: Satisfies FR-016; never includes `message`, `stack`, `url` or prompt text.

## D6: Capability declaration

- **Decision**: Keep `costReporting: false` and `costControl: false`. The pinned descriptor has no
  token-reporting flag; verify against the schema and, if one exists, declare it only once the
  usage conformance cases pass.
- **Rationale**: Honest Capabilities; spec Story 3.

## D7: Stream end and precedence

- **Decision**: In `_drive`, an error event wins (`turn.failure` set from the event). If the
  consume loop ends without idle or error (send failure or closed stream) and not cancelled, set
  a `transient` failure. Cancellation is unchanged and never produces a failure.
- **Rationale**: FR-010, edge cases, SC-006 (exactly one error result).
