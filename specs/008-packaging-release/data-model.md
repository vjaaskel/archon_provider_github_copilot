# Data Model: Packaging, release and end-to-end validation

## Plugin manifest

Repository-root file read by `archon plugin add`.

| Field | Value / rule |
| --- | --- |
| kind | `provider` |
| id | `github-copilot` |
| executable | `archon-provider-github-copilot` (the platform suffix is resolved by Archon from the asset name) |
| minimum Archon version | `0.19.0` or later; older versions are rejected at install |

## Release

| Field | Rule |
| --- | --- |
| tag | The version tag that triggers the workflow |
| assets | Exactly four executables plus `checksums.txt` |
| state | `building` → `published` only when all four builds succeed; otherwise `failed` (nothing published) |

## Release asset

| Field | Rule |
| --- | --- |
| name | `archon-provider-github-copilot-<os>-<arch>` with `.exe` on Windows |
| os / arch | `windows-x64`, `linux-x64`, `linux-arm64`, `darwin-arm64` (verified against Archon v0.20.2: OS tokens `windows`, `linux`, `darwin`) |
| checksum | SHA-256, listed in `checksums.txt` as `<hex>  <name>` |

## Diagnostic report

`ProviderDiagnoseResponse.checks`, each a contract `Check` (`id`, `label`, `status`, `message`,
`remedy`).

| Check id | ok | fail / warn | skip |
| --- | --- | --- | --- |
| `cli` | CLI found at resolved path | missing, or configured path invalid / not the Copilot CLI (distinct messages) | never |
| `auth` | user authenticated | not authenticated | CLI check failed |
| `models` | N models available (N ≥ 1) | zero models | CLI or auth check failed |

Rules: messages use fixed text plus the model count; no tokens, credentials, prompt text, exception
messages or raw CLI output. Every non-ok check has a `remedy`.

### CLI path resolution

1. `assistantConfig.cliPath` (when non-empty)
2. `COPILOT_CLI_PATH` environment variable
3. `PATH` lookup

## Smoke workflow

Nodes: write file → bash read-back → structured output (schema-validated) → cancelled turn →
resumed session. Outcome: pass/fail per step on Windows and Linux.
