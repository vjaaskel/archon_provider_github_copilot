# Contract: `_archon/check_credential` and `_archon/list_models`

Source of truth: the Archon `v0.20.2` schema as generated into
`src/archon_copilot/contract_models.py`. This document only states provider behaviour.

## `_archon/check_credential`

- Params: `ProviderCheckCredentialRequest` (all fields optional; `assistantConfig.cliPath`
  honoured, `env` passed to the runtime only).
- Result: `ProviderCheckCredentialResponse` (see data-model.md for the state table).
- Invalid params: JSON-RPC error `-32602`.

## `_archon/list_models`

- Params: `ProviderListModelsRequest` (`scope` required; `assistantConfig.cliPath` honoured;
  `userCredentials` supply an optional host-held token).
- Result: `ProviderListModelsResponse`.
- Invalid params: `-32602`.

## Descriptor

`credentials` becomes `{ "kind": "static", "specs": [ <spec> ] }` (see data-model.md).
Capabilities are unchanged (constitution II).

## Invariants

- Responses never contain credential values; `evidence`/`reason` are fixed phrases.
- Only the single writer writes to stdout; nothing else is printed.
- A transient fault is never `not_connected`.
