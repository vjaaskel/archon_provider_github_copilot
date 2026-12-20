# Contract: Sessions, Turns and Cancellation

Wire shapes come from the pinned Archon schema (generated `contract_models.py`); this lists the
behaviour layered on them.

## `session/new` (request)

Params: `ProviderNewSessionRequest` (`cwd`, `_meta.archon.request`). Result: `{ sessionId }`.
Uses `cwd`, `model`, `appendSystemPrompt`/`systemPrompt`, `env` and the effort from node config.
Invalid params → `-32602`.

## `session/prompt` (request)

Params: `ProviderPromptRequest` (`sessionId`, one text prompt item). Unknown `sessionId` →
`-32602`. During the turn the provider sends `_archon/chunk` notifications
(`ProviderChunkNotification`: `sessionId`, `chunk`). The response is
`ProviderPromptResponse { stopReason }` (`end_turn` or `cancelled`), sent after the `result` chunk.

### Chunk sequence per turn

```text
(agent_message_chunk | agent_thought_chunk | tool_call | heartbeat |
 tool_call_update | subtask | compaction | warning)*
result            # exactly one
settled           # only if not cancelled and no observed work
```

Every `tool_call` gets exactly one terminal `tool_call_update` (`completed`, `failed` or
`cancelled`) before `result`.

## `session/cancel` (notification)

Params: `ProviderCancelNotification { sessionId }`. Effects: abort the turn, close open tool calls
as `cancelled`, terminate descendant processes, no `settled`. No reply; unknown id or idle session
is ignored.

## Descriptor changes

`backgroundWork: "unobserved"`; `envInjection`, `effortControl`, `stopReasonReporting`,
`resolvedModelReporting`: `true`. Nothing else widens.
