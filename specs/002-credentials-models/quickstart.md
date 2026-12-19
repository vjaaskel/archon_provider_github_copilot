# Quickstart: Validating Credentials and Model Listing

## Prerequisites

```powershell
uv sync --all-groups
```

## Automated validation

```powershell
.\.venv\Scripts\python.exe -m pytest tests -k "credential or models or descriptor"
.\.venv\Scripts\prek.exe run --all-files
```

Expected: every status branch (`usable`, `not_connected`, `unusable` for no seat and policy
block, `check_failed`) and every list result (`models`, empty, `not_connected`, `unsupported`,
`failed`) passes against a fake Copilot client; the descriptor validates with a non-empty
`envVars` list; a sentinel token never appears in stdout, stderr, logs or the environment.

## Manual smoke (real CLI)

1. Send `initialize`, then `_archon/check_credential` with `{}` on stdin of
   `archon-provider-github-copilot`.
2. Logged out: expect `state: not_connected`. Logged in: expect `usable`.
3. Repeat with `assistantConfig.cliPath` set to a missing file: expect `check_failed`.
4. Send `_archon/list_models` with `{ "scope": "user" }`: expect `state: models`.

## Conformance

Run the Archon credential conformance cases from `conformance/` against the built executable
(see spec 001 quickstart for the harness).
