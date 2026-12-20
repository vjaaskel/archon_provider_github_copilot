# Research: Session resume

Findings come from the generated contract (`contract_models.py`, `contract/provider-contract.schema.json`),
the pinned SDK (`github-copilot-sdk` 1.0.35) and a live probe of the Copilot runtime on Windows.

## D1: Where the resume id arrives

- **Decision**: `session/new` carries `_meta.archon.request.resumeSessionId` (`ProviderSessionRequest`), next to
  `forkSession`. The resume is performed while handling `session/new`; the later `session/prompt` runs on
  the resumed session.
- **Rationale**: The contract has no separate resume method; `sessionId` in the response is mandatory.
- **Alternatives**: Resume lazily on the first prompt; rejected, it delays errors and complicates cancellation.

## D2: Resuming a Copilot session

- **Decision**: `client.resume_session(session_id, on_permission_request=..., working_directory=..., model=...,
  reasoning_effort=..., streaming=True, system_message=...)` with the same options as `create_session`,
  built from the current request (spec: current settings win).
- **Rationale**: The SDK accepts all of these on resume; the permission handler must be attached again.
- **Alternatives**: `create_session(session_id=...)`; does not continue history.

## D3: Detecting "session not found" (FR-004, FR-006)

- **Probe result**: `resume_session("does-not-exist")` raises `JsonRpcError(-32603)` with `data=None`; the only
  distinguishing signal is message text ("Session not found: ..."). An empty or malformed id also raises
  `-32603` (`Invalid sessionId`). `get_session_metadata(id)` returns `None` for an unknown well-formed id
  and raises `JsonRpcError(-32603)` for an empty or malformed id.
- **Decision**: Pre-flight with `get_session_metadata` before `resume_session`. `None`, a blank id, or a
  `JsonRpcError` from the metadata call mean "session not found". Message text is never read. Any other
  failure (process exit, timeout, failure of `resume_session` itself) is a `SessionCreateError`, never
  "session not found".
- **Rationale**: Returns a structured signal (`None`) with zero model work, satisfying FR-005/FR-006. A race
  where the session vanishes between the two calls surfaces as a generic failure, which is safe.
- **Alternatives**: Match `-32603` plus message text (violates FR-006 and Constitution III); call
  `list_sessions` (heavier, same information).

## D4: Reporting "session not found" through the protocol

- **Decision**: `sessionNotFound` exists only on the prompt `result`. So `session/new` with an unknown resume id
  still succeeds: it registers a stub record with a provider-generated id (`uuid4`), no Copilot session, and
  stops the client. The first `session/prompt` on a stub makes no model call and emits one `result`
  `{ sessionNotFound: true, text: "", stopReason: "end_turn", tokensUnknown: true }` with no `sessionId`,
  `isError` or `failure`, then the stub is removed.
- **Rationale**: Fits the contract without inventing methods; satisfies "no model work" and lets Archon start
  fresh with no resume id (FR-007).
- **Alternatives**: Fail `session/new` with a JSON-RPC error (no contract slot for the flag).
- **Assumption to verify**: Archon treats a `sessionNotFound` result without `isError` as the fall-back
  signal; confirmed by the conformance resume cases (FR-011).

## D5: Session id on every result (FR-001)

- **Decision**: Already set from `Turn.session_id`; keep it. For resumed sessions use `session.session_id`
  of the resumed session (equal to the requested id). Set `resumed: true` on results of resumed turns.
- **Rationale**: `resumed` is a contract field meant for this.
- **Alternatives**: Separate early session-id event; not needed, the result always carries it (spec assumption).

## D6: Capabilities and fork (FR-008, spec US3)

- **Decision**: `sessionResume: true`; `sessionFork` stays omitted. A request with `forkSession: true` is rejected
  with `-32602` ("Unsupported request"), never treated as a resume.
- **Rationale**: Constitution II; the contract field `sessionFork` is optional.

## D7: Cancellation and settings on resume

- **Decision**: A resumed record behaves exactly like a created one (same `SessionRecord`, same turn
  driver, cancel path). A cancelled resumed turn leaves the Copilot session on disk, so it stays resumable.
  Request settings override the original ones.
- **Rationale**: No new lifecycle code; FR-009.
