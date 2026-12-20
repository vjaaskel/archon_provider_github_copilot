# Data Model: Tool permissions and protected paths

## ProtectedPatterns

Compiled form of the configured `protectedPaths` list.

| Field | Type | Notes |
| --- | --- | --- |
| `patterns` | tuple of (text, compiled regex) | Order preserved; first match wins |

- Validation: each item must be a non-empty string without NUL that compiles; otherwise `ProtectedPatternError`.
- Separators are normalised to `/`; matching is case-insensitive on Windows only.
- `match(candidate) -> str | None` returns the matching pattern text.

## PathPolicy

| Field | Type | Notes |
| --- | --- | --- |
| `root` | resolved, normcased cwd | Real location of the session working directory |
| `protected` | `ProtectedPatterns` | Empty by default |

Operations: `check_path(path) -> Decision`, `check_args(tool, args) -> Decision`, `check_permission(request) -> Decision`.

## Decision

| Field | Type | Notes |
| --- | --- | --- |
| `allowed` | bool | |
| `reason` | `DenialReason` or None | Set when denied |
| `pattern` | str or None | Only for `protected_path` |

`DenialReason` enum: `outside_working_directory`, `protected_path`, `unevaluable`.

Rule order: `unevaluable` (cannot parse) → `protected_path` → `outside_working_directory` → allow. Unknown permission
kinds deny as `unevaluable`.

## DenialReporter

Holds `LogEmitter` and a set of denied tool call ids. `report(tool, decision, call_id)` emits one `TOOL_DENIED` log
entry unless `call_id` was already reported.

## Denial log entry (`_archon/log`)

| Field | Value |
| --- | --- |
| `level` | `warn` |
| `msg` | static text: "Denied a tool call" |
| `bindings.event` | `tool_denied` |
| `bindings.tool` | tool or permission kind name |
| `bindings.reason` | `DenialReason` value |
| `bindings.pattern` | configured pattern, only for `protected_path` |

Never contains argument values, paths, file contents, credentials or prompt text.

## State transitions

None; the policy is stateless apart from the reporter's de-duplication set, which lives for one session.
