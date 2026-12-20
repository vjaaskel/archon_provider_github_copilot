# Contract: result chunk usage and failure

Applies to the `result` chunk sent in `_archon/chunk`. Field names come from the generated
`ProviderChunk1`, `TokenUsage` and `ProviderFailure` models; they are not redefined here.

## Success

```json
{ "type": "result", "sessionId": "s1", "text": "...", "stopReason": "end_turn",
  "tokens": { "input": 120, "output": 40, "cacheRead": 10, "cacheWrite": 0, "total": 160 } }
```

## Failure

```json
{ "type": "result", "sessionId": "s1", "text": "", "stopReason": "end_turn", "isError": true,
  "tokens": { "input": 120, "output": 0 },
  "failure": { "class": "rate_limited", "retryAfterMs": 30000,
               "evidence": "errorType=rate_limit;status=429" } }
```

## Rules

- Never `cost`; `tokens` sums every `assistant.usage` event of the turn; failed turns keep
  usage accumulated so far; no usage events means `tokensUnknown: true`.
- `failure.class` is one of the contract `Class` values; mapping in research D3.
- `retryAfterMs` only for `rate_limited` with a valid delay.
- `evidence` never contains message text, stack, url or prompt text.
- Cancelled turns have no `failure`. Exactly one `result` per turn.
