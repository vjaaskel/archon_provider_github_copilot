# Data Model: Structured output

## Output format (input)

From the contract: `{ "type": "json_schema", "schema": { ... } }` on `session/new` (`ProviderSessionRequest.outputFormat`).
Stored as `SessionRecord.output_schema: dict[str, Any] | None`. Absent means the feature is inactive (FR-008).

## Validation outcome (internal, `structured.py`)

| Field | Type | Notes |
| --- | --- | --- |
| `ok` | bool | True only for exactly one JSON value that conforms |
| `value` | JSON value | Set when `ok`; may be any JSON type the schema allows |
| `reason` | `not_json` / `empty` / `schema_violation` / `schema_invalid` | Set when not `ok` |

## Result changes (`ProviderChunk1`)

| State | `structuredOutput` | `isError` | `failure` |
| --- | --- | --- | --- |
| No output format | absent | unchanged | unchanged |
| Conforming | parsed value | absent | absent |
| Non-conforming | absent | true | `{class: schema_unmet, evidence: "schema_unmet;reason=<reason>"}` |
| Other failure or cancel | absent | per existing logic | unchanged; no validation |

`text`, `sessionId`, `tokens`/`tokensUnknown`, `resumed` stay as today in every row.

## State

Per turn: `text collected -> (no failure, not cancelled, schema set) -> validate -> result`. No retry transition.
