# Contract: Tool permissions and protected paths

External surfaces this feature touches. The Archon wire contract itself is unchanged.

## 1. Provider configuration (node or assistant config)

| Key | Type | Default | Behaviour |
| --- | --- | --- | --- |
| `protectedPaths` | array of string | `[]` | Glob patterns; `**` spans directories, `*`/`?` stay in a segment. Matched after path normalisation. |

An invalid entry makes session creation fail with invalid params before any Copilot client starts. No descriptor
change: `protectedPaths` is already in `configSchema`, and capabilities declare no hooks, MCP, skills or tool lists.

## 2. Decisions returned to Copilot

| Hook | Allow | Deny |
| --- | --- | --- |
| `on_permission_request` | `PermissionDecisionApproveOnce()` | `PermissionDecisionReject(feedback="<static text>")` |
| `hooks.on_pre_tool_use` | `None` or `{"permissionDecision": "allow"}` | `{"permissionDecision": "deny", "permissionDecisionReason": "<static text>"}` |

Feedback and reason text are fixed per reason and never include arguments.

## 3. Permission kinds

| Kind | Rule |
| --- | --- |
| `read`, `write` | Path inside cwd and not protected |
| `shell` | All `possible_paths` inside cwd; no protected token in the command text or paths |
| `url`, `mcp`, `memory`, `hook`, `custom-tool`, unknown, managed-approval-required | Always denied |

## 4. Denial log notification (`_archon/log`)

```json
{"jsonrpc":"2.0","method":"_archon/log","params":{"level":"warn","msg":"Denied a tool call",
 "bindings":{"event":"tool_denied","tool":"view","reason":"protected_path","pattern":"inventories/**/hosts*"}}}
```

- Exactly one per denied call; `pattern` only when `reason` is `protected_path`.
- Validated against `ProviderLogNotification`; written only through the single writer.

## 5. Session options set by the provider

`enable_config_discovery=False`, `skip_custom_instructions=True`, `enable_skills=False`, `enable_file_hooks=False`,
`enable_on_demand_instruction_discovery=False`, `mcp_servers={}`, `working_directory=<cwd>`, plus the handlers above.
Applied on create and on resume.

## 6. Documentation

README states: the protected-path check inspects tool arguments only, is a tripwire and not a security barrier, and
encrypted content remains the real protection (FR-013).
