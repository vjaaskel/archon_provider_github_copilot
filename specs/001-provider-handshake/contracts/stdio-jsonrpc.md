# Contract: stdio JSON-RPC

The authoritative contract is `contract/provider-contract.schema.json` (Archon `v0.20.2`). This file summarises the behaviour the plugin guarantees in this feature.

## Transport

- Executable: `archon-provider-github-copilot`; stdin/stdout, UTF-8, one JSON message per `\n`-terminated line; max 16 MiB per line excluding the newline.
- stdout: JSON-RPC only. stderr: free-form diagnostics (no credentials or prompt text).

## Behaviour

| Input | Output |
| --- | --- |
| Request `initialize` (valid) | Response: ACP `protocolVersion` 1, `agentCapabilities._meta.archon` = descriptor |
| Request, unknown method | Error `-32601`, same `id` |
| Request, unknown fields in params | Error `-32602`, same `id` |
| Notification, unknown method | No output |
| Line not valid JSON | Error `-32700`, `id: null` |
| Line over 16 MiB | Error `-32600`, `id: null`; later lines still processed |
| Blank line | Ignored |
| stdin EOF | Process exits 0 within 2 s |

## Outgoing notification

`_archon/log` `{ level, msg, bindings }` with enum-valued bindings, per the schema.

## Exit codes

0 on EOF; non-zero on startup failure, with diagnostics on stderr only.
