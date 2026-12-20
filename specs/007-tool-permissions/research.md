# Research: Tool permissions and protected paths

No NEEDS CLARIFICATION remained in the Technical Context. Findings are from the pinned SDK (1.0.35) source.

## D1: Two enforcement points, one policy

- **Decision**: Implement `on_permission_request` (kinds `read`, `write`, `shell`, others) and `hooks.on_pre_tool_use`
  (all tools, `toolName` + `toolArgs`). Both call one `PathPolicy.decide(...)`.
- **Rationale**: Permission requests carry typed paths (`path`, shell `possible_paths`) but only for tools that ask;
  the pre-tool-use hook sees every call's arguments, which FR-005 requires. Constitution V names both.
- **Alternatives**: Permission handler only (misses non-asking tools); hook only (misses typed path data and the
  default-deny for unknown permission kinds).

## D2: Path normalisation

- **Decision**: Resolve relative paths against the session cwd, then `os.path.realpath` (collapses `..`, follows
  symlinks, works for not-yet-existing files), then `os.path.normcase`, and compare by path parents. Other drives and
  UNC paths are not parents of the cwd, so they are outside.
- **Rationale**: Reuses the approach already in `permissions.py`; satisfies FR-003 and the new-file edge case.
- **Alternatives**: `Path.resolve(strict=True)` (fails for new files); string prefix checks (escape via `..`/case).

## D3: Glob matching for protected patterns

- **Decision**: Translate globs to regular expressions in `protected.py`: `**` spans separators, `*` and `?` stay
  inside a segment, `[...]` classes supported, separators normalised to `/`, case-insensitive on Windows only
  (`os.name == "nt"`). Patterns are relative to the cwd; matching candidates are made cwd-relative (or absolute
  patterns matched against absolute paths).
- **Rationale**: `PurePath.full_match` is 3.13+, `PurePath.match` has no `**` semantics, and `fnmatch` lets `*`
  cross separators. A small translator is ~40 lines and testable.
- **Alternatives**: `pathspec` dependency (extra supply-chain surface for a tripwire); `glob` module (needs files to
  exist).

## D4: Finding paths in arbitrary arguments

- **Decision**: Walk `toolArgs` (and shell `full_command_text`) recursively; for every string, test the whole string
  and each token from a shell-aware split (`shlex.split(posix=False)` fallback to whitespace split, quotes
  stripped). A token is a candidate if it matches a protected pattern after normalisation. Non-string, deeply nested
  (depth limit) or unparseable arguments are denied as `unevaluable`.
- **Rationale**: Covers file tools (`path`) and shell commands that mention a path (FR-005, scenario 2) without
  per-tool schemas. Indirect access is explicitly out of scope (FR-013).
- **Alternatives**: Per-tool argument schemas (brittle, breaks on new tools).

## D5: Which permission kinds are allowed

- **Decision**: `read` and `write` allowed when the path is inside cwd and not protected. `shell` allowed when every
  `possible_paths` entry is inside cwd, none is protected, and `full_command_text` has no protected token. All other
  kinds (`url`, `mcp`, `memory`, `hook`, `custom-tool`, unknown) are denied; requests flagged
  `managed_approval_required` are denied.
- **Rationale**: FR-001/FR-006 forbid blanket approval and require default deny; nodes still need to write files and
  run commands in the repo. Today only reads are approved, which blocks normal work.
- **Alternatives**: Keep reads only (spec User Story 1 requires writes inside cwd).

## D6: Denial logging with no secrets, exactly once

- **Decision**: Extend `LogEvent` with `TOOL_DENIED`; emit through `LogEmitter` with a static message and bindings
  `{event, tool, reason, pattern?}` where `reason` is an enum (`outside_working_directory`, `protected_path`,
  `unevaluable`) and `pattern` is the configured pattern text (operator-authored, not tool data). Tool name comes
  from the SDK, never argument values. A `DenialReporter` records denied `toolCallId`s so a call refused by one hook
  and seen by the other still logs once; calls without an id log once per decision.
- **Rationale**: Matches the existing "no caller text" logging rule and FR-007/FR-008. Handlers may be async, so
  `await emitter.emit(...)` is used directly.
- **Alternatives**: Log in both hooks (duplicates); log the offending path (could leak sensitive names).

## D7: Refusal shape

- **Decision**: Permission handler returns `PermissionDecisionReject(feedback=<static text>)`; pre-tool-use hook
  returns `{"permissionDecision": "deny", "permissionDecisionReason": <static text>}`. Static text never echoes
  arguments.
- **Rationale**: Lets the model see the denial and the turn continue (FR-009, SC-005).

## D8: Ambient configuration off

- **Decision**: `create_session`/`resume_session` options add `enable_config_discovery=False`,
  `skip_custom_instructions=True`, `enable_skills=False`, `enable_file_hooks=False`,
  `enable_on_demand_instruction_discovery=False`, `mcp_servers={}`; no `skill_directories`. Applied on resume too.
- **Rationale**: Each flag is a documented SDK session option; together they cover FR-010. The tool list check
  (scenario 2) is verified in the integration test against the fake and manually in quickstart against a real CLI.
- **Alternatives**: `available_tools` allow list (out of scope, FR-012); a temp `config_directory` (extra state).

## D9: Invalid pattern handling

- **Decision**: `ProtectedPatterns.parse` raises `ProtectedPatternError` for non-string, empty, NUL-containing or
  uncompilable patterns. `create_session` converts it to the existing `UnsupportedRequestError`-style invalid-params
  reply before any client is started (FR-011), logging `INVALID_PARAMS`.
- **Rationale**: Reuses an existing error path; no silent ignore.

## D10: Configuration source

- **Decision**: Read `protectedPaths` with a `read_config_list` helper next to `read_config_str`, from node config
  first, then assistant config; default empty.
- **Rationale**: Matches how `model` and `reasoningEffort` are read; schema entry already exists.
