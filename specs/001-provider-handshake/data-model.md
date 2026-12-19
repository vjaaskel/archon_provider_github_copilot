# Data Model: Provider Handshake

Shapes marked *(generated)* come from `contract_models.py`, produced from the pinned schema (`v0.20.2`); the descriptions here are for orientation only, and the schema is authoritative.

## ProviderPluginDescriptor *(generated)*

| Field | Value |
| --- | --- |
| `protocol` | `PROVIDER_PLUGIN_PROTOCOL` of the pin (8) |
| `id` | `github-copilot` |
| `displayName` | "GitHub Copilot" |
| `version` | package version from `importlib.metadata` |
| `capabilities` | minimal `ProviderCapabilities` (no fork, hooks, MCP, skills, spend limit; structured output `best-effort` only if the schema requires a value) |
| `credentials` | placeholder catalog (static, empty or single placeholder as the schema allows) |
| `configSchema` | JSON Schema object with `model` (string), `reasoningEffort` (string enum), `cliPath` (string), `protectedPaths` (array of string) |
| `config` | optional `{install, run, snapshot}`, only if the schema has it |

Validation: serialised descriptor validates against the pinned schema; `protocol` equals the pin.

## ProviderInitializeRequest / Response *(generated)*

Response: `{ protocolVersion: 1, agentCapabilities: { _meta: { archon: <descriptor> } }, ... }` with other ACP fields as required by the schema.

## JSON-RPC message *(generated, `ProviderRpcMessage`)*

Request (`id`, `method`, `params`), Response, Error (`code`, `message`), Notification (no `id`).
Errors used: `-32700` parse, `-32600` invalid request/oversize, `-32601` method not found, `-32602` invalid params.

## ProviderLogNotification *(generated)*

`method: _archon/log`, params `{ level, msg, bindings }`; `bindings` values restricted to the schema's enums.

## Internal (hand-written)

- `Line`: bytes ≤ 16 MiB (`PROVIDER_PLUGIN_MAX_MESSAGE_BYTES`) excluding newline.
- `FrameResult`: `Message(bytes)` | `Oversized` | `Eof`.
- `StdoutWriter`: lock-guarded `write(message) -> None`, flush per message.

## State

Stateless apart from the stdin-open flag; the transition is `running → draining → exited` on EOF.
