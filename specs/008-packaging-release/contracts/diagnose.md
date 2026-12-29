# Contract: Diagnose

Request: `ProviderDiagnoseRequest` (`model`, `assistantConfig`). Response:
`ProviderDiagnoseResponse` with `checks: Check[]`. Types come from the generated
`contract_models.py`. Wire method name, verified against Archon v0.20.2
(`provider-contract/src/plugin/serve.ts`): `_archon/diagnose`. No descriptor capability flag is
required; an unsupported provider would answer JSON-RPC error `-32601`.

## Checks (in order)

| `id` | `label` | Outcomes |
| --- | --- | --- |
| `cli` | Copilot CLI | `ok`; `fail` missing (remedy: install, or set `cliPath` / `COPILOT_CLI_PATH`); `fail` invalid path (remedy: fix the configured path) |
| `auth` | Copilot sign-in | `ok`; `fail` not authenticated (remedy: sign in with the Copilot CLI); `skip` when `cli` failed |
| `models` | Copilot models | `ok` with count; `fail` zero models; `skip` when `cli` or `auth` failed |

## Rules

- CLI location precedence: `assistantConfig.cliPath` > `COPILOT_CLI_PATH` > `PATH`.
- Messages and remedies are fixed text plus the model count only: no tokens, credentials, prompt
  text, exception messages or raw CLI output.
- Written through the single stdout writer; unrelated stdout output is forbidden.
- Healthy setup: all three checks `ok`, so Archon's doctor check passes.
