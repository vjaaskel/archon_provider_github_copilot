# Data Model: Credentials and Model Listing

Wire shapes come from the generated `contract_models.py` (never hand-edited).

## Credential specification

`CredentialSpec` in `descriptor.credentials.specs`:

| Field | Value |
| --- | --- |
| `vendor` | `github-copilot` |
| `displayName` | `GitHub Copilot` |
| `kinds` | `subscription`, `ambient` |
| `envVars` | `COPILOT_GITHUB_TOKEN`, `GH_TOKEN`, `GITHUB_TOKEN` |

Validation: `kinds` non-empty; each `envVars` entry non-empty.

## Credential status (`ProviderCheckCredentialResponse`)

| `state` | Extra fields | Produced when |
| --- | --- | --- |
| `usable` | `source` | authenticated and at least one enabled model |
| `not_connected` | `source` | not authenticated (no login, no token) |
| `unusable` | `source`, `evidence` | authenticated, no seat or models blocked by policy |
| `check_failed` | `source`, `evidence` | transient, CLI missing/crashed, timeout, unknown shape |
| `not_checked` | `source` | never produced by this feature |

`source` is `archon` (host-held credential used) or `native` (login/env).

## Model list result (`ProviderListModelsResponse`)

| `state` | Extra fields |
| --- | --- |
| `models` | `models: [ { id, label, reasoningLevels? } ]` (may be empty) |
| `not_connected` | none |
| `unsupported` | none |
| `failed` | `reason` (non-empty, credential-free) |

## Internal types (provider-side, not on the wire)

- **`AuthProbe`**: outcome of one SDK interaction: `is_authenticated`, `models` (list of
  SDK `ModelInfo`) or a raised, classified exception.
- **`FailureClass`**: enum `not_connected | unusable | transient | unsupported`, derived only
  from `isAuthenticated`, `ModelPolicy.state`, exception type and `JsonRpcError.code`.
- **Host-held credential**: held only in a local variable for the lifetime of one client;
  never logged, stored or placed in `env`.

## State transitions

None persisted. Each request builds a client, probes, maps, stops the client.
