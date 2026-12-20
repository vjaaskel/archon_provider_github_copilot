# Data Model: Sessions, Streaming Turns and Cancellation

All wire types are the generated models in `contract_models.py`; this lists provider-internal state.

## SessionRecord

| Field | Notes |
| --- | --- |
| `session_id` | Archon-facing id (the Copilot session id); non-empty |
| `client` | `CopilotClientLike`, owned by this session, stopped on close |
| `session` | SDK session; one per record, reused for every turn |
| `cwd`, `model`, `reasoning_effort` | from `session/new` |
| `active_turn` | `Turn \| None`; at most one |

Registry: `dict[str, SessionRecord]`. Unknown id on prompt → JSON-RPC protocol error
(`-32602`), never an implicit session.

## Turn

| Field | Notes |
| --- | --- |
| `text_parts` | accumulated assistant text → result `text` (empty if none) |
| `open_tools` | `dict[tool_call_id, ToolCall]` |
| `closed_tools` | set of ids already closed (drops duplicate completions) |
| `errored` | set by `session.error` / failed send → `isError` |
| `cancelled` | set by `session/cancel`; suppresses `settled` |
| `done` | result emitted; later cancel is a no-op |

State: `running → idle → result_emitted → settled?` or `running → cancelled → result_emitted`.

## ToolCall

`tool_call_id`, `name`, `last_output_at` (monotonic time of last progress/shell output).
Closed exactly once (`completed` | `failed` | `cancelled`). Output after close is ignored.

## Rules

- Chunks are emitted in event order from one queue consumer.
- Result: `{sessionId, text, isError?, stopReason}`; `cost` and `tokens` never set (out of scope).
- Settled only if not cancelled and no tool call has `last_output_at` within the activity window.
- Cancel with no turn, or repeated cancel: no-op.
