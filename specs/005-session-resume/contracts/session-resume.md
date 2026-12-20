# Contract: Session resume

All shapes are defined by the pinned Archon contract (`contract/provider-contract.schema.json`); this file
only states how the provider uses them.

## Handshake

`initialize` result capabilities: `sessionResume: true`; `sessionFork` is not declared.

## `session/new`

| Request | Provider behaviour |
| --- | --- |
| no `resumeSessionId` | create a new Copilot session (unchanged) |
| `resumeSessionId` known | resume it with the request's cwd, model, effort and system prompt; response `sessionId` is the resumed id |
| `resumeSessionId` unknown, blank or malformed | respond with a generated `sessionId`; no Copilot session is opened |
| `forkSession: true` | error `-32602` "Unsupported request" |
| resume fails for another reason | error `-32603` "Could not create the session" |

## `session/prompt` on a resumed session

Same chunks as a fresh turn. The `result` chunk carries `sessionId` and `resumed: true`.

## `session/prompt` on a not-found stub

No model call. Exactly one chunk, then the prompt response with `stopReason: end_turn`:

```json
{ "type": "result", "text": "", "stopReason": "end_turn", "tokensUnknown": true, "sessionNotFound": true }
```

No `settled` chunk follows (no work happened). Archon then starts a fresh `session/new` without a resume id.
