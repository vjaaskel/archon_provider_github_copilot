# Data Model: Session resume

## SessionRecord (existing, `sessions.py`)

| Field | Change |
| --- | --- |
| `session_id` | unchanged; Copilot id, or generated id for a stub |
| `client`, `session` | `session` may be `None` for a stub |
| `resumed: bool` | new; true when created by `resume_session` |
| `not_found: bool` | new; true for a stub made for an unknown resume id |

State transitions:

```text
session/new (no resume id)        -> active (resumed=False)
session/new (resume id, found)    -> active (resumed=True)
session/new (resume id, unknown)  -> stub (not_found=True, client stopped)
session/new (forkSession=true)    -> rejected, -32602
stub + session/prompt             -> result sessionNotFound, stub removed
active + session/prompt           -> result (sessionId, resumed when applicable)
```

## Turn result (existing `ProviderChunk1`)

| Field | Rule |
| --- | --- |
| `sessionId` | always the Copilot session id when one exists; absent for a stub result |
| `resumed` | `true` for turns on a resumed session; omitted otherwise |
| `sessionNotFound` | `true` only for a stub result; never together with `failure` |

## Validation rules

- A blank (empty or whitespace) resume id is "session not found".
- `get_session_metadata` returning `None` or raising `JsonRpcError` is "session not found"; every other
  error is a `SessionCreateError`.
- `forkSession: true` is never accepted.
