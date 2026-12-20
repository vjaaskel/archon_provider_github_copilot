# Contract: Structured output

Source of truth: the Archon provider contract at the pinned release (protocol 8); field names below are read from
the generated `contract_models.py`.

## Request

`session/new` params may include `outputFormat: { "type": "json_schema", "schema": <JSON Schema object> }`.

## Provider to Copilot

`session.send(prompt, response_schema=<schema>)` for every prompt of the session. No call when `outputFormat` is
absent or the schema is invalid.

## Result chunk (`_archon/chunk`, `type: "result"`)

Success:

```json
{ "type": "result", "sessionId": "...", "text": "{\"a\":1}", "structuredOutput": { "a": 1 }, "stopReason": "end_turn", "tokens": { } }
```

Mismatch (not JSON, empty, wrong shape, invalid schema):

```json
{ "type": "result", "sessionId": "...", "text": "...", "isError": true,
  "failure": { "class": "schema_unmet", "evidence": "schema_unmet;reason=schema_violation" },
  "stopReason": "end_turn", "tokens": { } }
```

Rules: no `structuredOutput` on error; no retry or re-prompt; evidence never contains response text, schema values
or prompt text; any other failure or cancellation is reported unchanged without validation.

## Capabilities (`initialize` descriptor)

`structuredOutput: "best-effort"`; `structuredOutputCorrection` omitted (none).
