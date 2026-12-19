# Research: Credentials and Model Listing

Resolved against the pinned SDK `github-copilot-sdk` 1.0.35 and the generated contract models
(Archon `v0.20.2`, protocol 8).

## R1. Token environment variables

- **Decision**: `credentials.specs` holds one spec: vendor `github-copilot`, display name
  `GitHub Copilot`, kinds per R2, and `envVars`
  `[ COPILOT_GITHUB_TOKEN, GH_TOKEN, GITHUB_TOKEN ]`.
- **Rationale**: the `CopilotClient` docstring (`client.py`, `use_logged_in_user`) names exactly
  these three variables as the ones the runtime reads, in that priority order.
- **Alternatives**: listing only `GITHUB_TOKEN` (misses the higher-priority variables); reading
  the variables ourselves (violates the no-credential-handling rule).

## R2. Credential spec kinds

- **Decision**: `kinds: [ "subscription", "ambient" ]`. `subscription` covers a Copilot seat via
  token; `ambient` covers a logged-in Copilot CLI that Archon cannot see.
- **Rationale**: `Kind` enum allows `api_key | subscription | ambient`; `UserCredentials`
  and `current_credential` only carry `api_key`/`oauth`, so Copilot tokens are not modelled as
  API keys. `descriptor.py` currently emits `specs: []`.
- **Alternatives**: `api_key` (a GitHub token is not a vendor API key; would make Archon store
  it as one).

## R3. Auth source and host-held credential

- **Decision**: Build the client with `use_logged_in_user=True` and no token by default. If the
  host supplies a credential (`userCredentials` in `list_models`, or
  `_archon/current_credential` when a session id exists), pass it as `github_token` for that
  client only; never put it in `env`, logs or state, and drop it with the client.
- **Rationale**: the SDK gives `github_token` priority over other methods, and
  `use_logged_in_user` defaults to `True` unless a token is set; env tokens are used otherwise.
  `check_credential` requests carry no session id, so env/login are the sources there; the
  request's own `env` mapping is passed through as the runtime `env` only when present.
- **Alternatives**: exporting the token into `os.environ` (forbidden by constitution V).

## R4. Status classification from structured fields

- **Decision**: classify with this decision table, never message text:

  | Signal | check_credential | list_models |
  | --- | --- | --- |
  | `GetAuthStatusResponse.isAuthenticated` false | `not_connected` | `not_connected` |
  | Authenticated, `list_models` returns models | `usable` | `models` |
  | Authenticated, model list empty or all `ModelInfo.policy.state == "disabled"` | `unusable` | `models` (empty list or enabled subset) |
  | `JsonRpcError` with code in the auth/forbidden set (see below) | `unusable` | `failed` |
  | `ProcessExitedError`, `OSError`, `TimeoutError`, `RuntimeError`, other `JsonRpcError`, unknown shape | `check_failed` | `failed` |
  | Runtime method not found (`JsonRpcError.code == -32601`) | `check_failed` | `unsupported` |

- **Rationale**: the SDK exposes `isAuthenticated` (bool), `ModelPolicy.state`
  (`enabled|disabled|unconfigured`), and `JsonRpcError.code`/`.data`. There is no dedicated
  "no seat" field, so a seat-less authenticated user surfaces as an empty/disabled model list
  or a structured JSON-RPC error; both map to `unusable`. Unknown shapes fall to `check_failed`
  so a transient fault is never `not_connected` (FR-007).
- **Open item for implementation**: the exact `JsonRpcError.code` values for forbidden/no-seat
  are not documented by the SDK; record them in a single constant after observing a real
  runtime, defaulting to `check_failed` until verified. Tests use a fake client.
- **Alternatives**: parsing `statusMessage` (forbidden by FR-010).

## R5. Evidence strings

- **Decision**: `evidence`/`reason` (required non-empty for `unusable`, `check_failed`,
  `failed`) are fixed, credential-free phrases keyed by the failure class plus the exception
  type name and JSON-RPC code.
- **Rationale**: SDK exception text may include untrusted or sensitive data (`JsonRpcError.data`
  is documented as untrusted); fixed phrases guarantee no leak (FR-013).

## R6. Model mapping

- **Decision**: `ModelInfo.id` → `Model1.id`, `ModelInfo.name` → `label`,
  `supported_reasoning_efforts` → `reasoningLevels` (omitted when `None`). Models whose
  `policy.state == "disabled"` are excluded.
- **Rationale**: matches `Model1` fields; SC-002 compares against the runtime list.

## R7. `cliPath` and timeouts

- **Decision**: build `CopilotClient(connection=StdioRuntimeConnection(path=cliPath))` when
  `assistantConfig.cliPath` is set, else default connection. Wrap start + calls in
  `asyncio.timeout(10)` (3.11 compatible) and always `stop()` the client in `finally`.
  A missing or crashing CLI raises `OSError`/`ProcessExitedError`/`RuntimeError` →
  `check_failed`.
- **Rationale**: FR-014, SC-006. The SDK also reads `COPILOT_CLI_PATH`; the explicit path wins.
- **Alternatives**: long-lived shared client (stale state; spec requires answers reflect
  current state). Per-request client is simple and concurrency-safe.

## R8. Dispatch integration

- **Decision**: add `_archon/check_credential` and `_archon/list_models` handlers to
  `Dispatcher._handle_request`, validating params with `ProviderCheckCredentialRequest` /
  `ProviderListModelsRequest` (strict, `-32602` on failure) and serializing with the generated
  response models. The `source` field is `archon` when a host-held credential was used,
  otherwise `native`.
- **Rationale**: `Source` enum is `archon | native`; the existing dispatcher already returns
  `-32601` for unknown methods and has the validation pattern.
- **Open item**: `current_credential` is a provider→host request, so the writer/reader needs
  request-id correlation. Scoped to a small `HostRequester` in the plan; if the conformance
  cases do not need it for these two methods, only the `userCredentials` path is wired.
