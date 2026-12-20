# Data Model: Token Usage and Typed Failures

## UsageTotals (new, `usage.py`)

| Field | Type | Rule |
| --- | --- | --- |
| input | int | sum of `input_tokens`, `None` = 0 |
| output | int | sum of `output_tokens` |
| cache_read | int | sum of `cache_read_tokens` |
| cache_write | int | sum of `cache_write_tokens` |
| reasoning | int | tracked, not emitted (research D2) |
| calls | list[Call] | one entry per `assistant.usage` event |

Output: contract `TokenUsage` (`input`, `output`, `cacheRead`, `cacheWrite`, `total`, `calls`).
`cost` is never set. Negative or non-integer inputs count as 0.

## Failure (contract `ProviderFailure`)

| Field | Type | Rule |
| --- | --- | --- |
| class | `Class` | classified from structured fields only |
| retryAfterMs | int or absent | only for `rate_limited`, valid non-negative int |
| evidence | str (min 1) | built from `errorType`, `errorCode`, `statusCode`; never `message` |

## Turn (changed, `turn.py`)

- Adds `usage: UsageTotals` and `failure: ProviderFailure | None`.
- `errored` stays; it is true iff `failure` is set.
- `build_result`: always adds `tokens` once at least one usage event arrived, otherwise
  `tokensUnknown: true`; adds `isError: true` and `failure` for failed turns.

## State transitions

```text
running --usage event--> running (totals updated)
running --session.error--> failed (failure classified)
running --session.idle--> completed
running --stream ends/send fails, no error--> failed (transient)
running --cancel--> cancelled (no failure)
```

Exactly one `result` is emitted on any terminal transition.
