# Research: Structured output

## D1. Where the schema arrives

- **Decision**: Read `outputFormat` from the `session/new` request (`ProviderSessionRequest.outputFormat`), store the
  schema on `SessionRecord`, and apply it to every prompt of that session (including resumed sessions).
- **Rationale**: In contract protocol 8, `outputFormat` is a session request field, not a prompt field.
- **Alternatives**: Per-prompt format; rejected because the contract has no such field.

## D2. Passing the schema to Copilot

- **Decision**: `session.send(prompt, response_schema=<schema dict>)`. SDK 1.0.35 turns it into
  `responseFormat: {type: json_schema, jsonSchema: {name: "response", strict: true, schema}}`.
- **Rationale**: Supported public API; no raw RPC needed. Experimental, so never trusted (D3).
- **Alternatives**: Instructing the model through the system prompt only; rejected as weaker and it alters prompts.

## D3. Local validation

- **Decision**: Always validate with `jsonschema` (`Draft202012Validator`, `check_schema` first). The response text
  must be exactly one JSON value: `json.loads` on the text, no stripping of fences or surrounding prose; empty text
  is a mismatch. Booleans are not accepted as numbers (jsonschema default).
- **Rationale**: FR-003/FR-004 and the edge case on wrapped output. `jsonschema` is already locked as a dev
  dependency (4.26.0); it becomes a runtime dependency via `uv add`.
- **Alternatives**: Pydantic `TypeAdapter` cannot validate arbitrary JSON Schema; hand-written checks are incomplete.

## D4. Failure shape

- **Decision**: Result with `isError: true`, `failure.class = "schema_unmet"` (exists in the generated `Class` enum),
  `stopReason: end_turn`, usage included, no `structuredOutput`. `evidence` is a fixed token:
  `schema_unmet;reason=not_json|empty|schema_violation|schema_invalid`, never response text, instance values or
  prompt text. Optionally `errors` is left unset.
- **Rationale**: FR-005, FR-013, Principle III. A `schema_unmet` failure is distinct from transport failures.
- **Alternatives**: Putting the jsonschema message in evidence; rejected because it quotes response data.

## D5. Large responses

- **Decision**: Run parse and validation in `asyncio.to_thread` so the loop keeps serving heartbeats and cancel.
- **Rationale**: FR edge case "does not hang the turn"; cheap to do.
- **Alternatives**: Size cap; rejected, since the spec defines no limit.

## D6. Invalid schema handling

- **Decision**: Check the schema with `check_schema` at prompt time, before `send`; on failure emit the
  `schema_unmet` result (`reason=schema_invalid`) with `tokensUnknown`, no Copilot call.
- **Rationale**: FR-009 requires a typed failure rather than a protocol error; the contract schema does not stop
  semantically invalid schemas at `session/new`, so failing the session would lose the typed result.
- **Alternatives**: Reject at `session/new` with `-32602`; rejected because FR-009 asks for a typed turn failure.

## D7. Precedence and capabilities

- **Decision**: If `turn.failure` or `turn.cancelled` is set, validation is skipped and that outcome is reported
  unchanged (FR-010). Descriptor already says `best-effort` with no `structuredOutputCorrection`; add tests only.
- **Rationale**: FR-010..FR-012, Principle II.
