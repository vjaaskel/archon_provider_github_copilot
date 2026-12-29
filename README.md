# archon-copilot

An [Archon](https://github.com/coleam00/Archon) provider plugin that runs workflow
nodes on GitHub Copilot. It implements the stdio JSON-RPC handshake (the
`initialize` request, error handling, `_archon/log` notifications and shutdown on stdin
EOF), credential and model discovery, and sessions with streamed turns and cancellation.

The executable is `archon-provider-github-copilot` (provider id `github-copilot`).
Supported Python: 3.11+.

## Installation

Prerequisites: the GitHub Copilot CLI installed and signed in. If it is not on `PATH`,
set `assistantConfig.cliPath` or the `COPILOT_CLI_PATH` environment variable
(precedence: `cliPath`, then `COPILOT_CLI_PATH`, then `PATH`).

```powershell
archon plugin add vjaaskel/archon_provider_github_copilot@<tag>
```

Without `@<tag>` the latest GitHub release is installed. Archon verifies the downloaded
executable against the release `checksums.txt`; the plugin needs Archon `>=0.19.0`.
Restart a running Archon server after installing or updating.

Supported platforms: Windows x64, Linux x64, Linux arm64 and macOS arm64 (only Windows
and Linux x64 are validated). Limitations: the binaries are unsigned, so antivirus or OS
policy may block them, and macOS Intel is unsupported.

## Credentials and models

The descriptor declares one static credential spec (`GitHub Copilot`, kinds
`subscription` and `ambient`) listing the token variables the Copilot runtime reads:
`COPILOT_GITHUB_TOKEN`, `GH_TOKEN` and `GITHUB_TOKEN`. A logged-in Copilot CLI also works.

- `_archon/check_credential` answers `usable`, `not_connected`, `unusable` or
  `check_failed`. A transient fault is never reported as `not_connected`.
- `_archon/list_models` answers `models`, `not_connected`, `unsupported` or `failed`.
- `assistantConfig.cliPath` selects the Copilot CLI executable for both methods.
- Each request starts a short-lived runtime with a 10 s timeout. No credential is
  stored, refreshed, logged or placed in the environment; a host-supplied token
  reaches the SDK in memory only.

## Sessions and turns

- `session/new` starts a Copilot runtime and session (model, reasoning effort, appended
  system prompt, working directory and host token come from the request).
- `session/prompt` streams `_archon/chunk` notifications (message and thought chunks,
  tool calls and their closing updates, heartbeats, compaction, warnings), then one
  `result` and, unless shell output is still recent, `settled`. It answers with a
  `stopReason`. One turn runs per session at a time.
- `session/cancel` (a notification) aborts the turn, closes open tool calls as
  `cancelled`, kills processes spawned by tools and ends the turn with `cancelled`.
- **Resume**: `session/new` with `resumeSessionId` resumes that Copilot session with the
  request's current settings; results carry `sessionId` and `resumed: true`. An unknown,
  blank or malformed id still succeeds with a provider-generated id; its first
  `session/prompt` makes no model call and returns one `result` with
  `sessionNotFound: true` (no `settled`), after which the host starts a fresh session.
  Other resume failures are `-32603`.
- **Fork**: `resumeSessionId` with `forkSession: true` forks the source session through
  the Copilot SDK's experimental `sessions.fork` RPC, resumes the copy and reports the
  copy's id; the source conversation is unchanged. A failing fork or resume is `-32603`;
  it never falls back to a fresh session or to the source. Needs the Copilot CLI and SDK
  versions the provider is tested with (SDK 1.0.35, CLI 1.0.129 or newer); each fork adds
  one `session.info` notice event to the source session's log.
- Prompts and credentials are never logged.

## Tool permissions and protected paths

Tool calls are decided by the provider itself; nothing prompts a person. A call is
allowed only when every path it uses resolves (symlinks included) inside the session
working directory. Reads, writes and shell commands are checked this way; URL, MCP,
memory, hook, custom-tool and unknown permission kinds are always denied, as is
anything the provider cannot evaluate. The refusal is returned to the model and the
turn continues. Ambient Copilot configuration, instructions, skills, file hooks and
MCP servers are never loaded, on new and resumed sessions.

`protectedPaths` (node config, else assistant config) is a list of globs matched
against tool arguments after path normalisation: `**` spans directories, `*` and `?`
stay within one segment, `[...]` is a character class. Either separator style works,
and matching ignores case on Windows only. Patterns are relative to the working
directory (absolute patterns match absolute paths), for example
`inventories/**/hosts*`. An invalid pattern fails session creation with `-32602`.

Each denial emits one `_archon/log` warning (`event: tool_denied`) with the tool, the
reason (`outside_working_directory`, `protected_path`, `unevaluable`) and, for protected
paths, the matched pattern; it never includes argument values.

| Check | Inspects | Guarantee |
| --- | --- | --- |
| Working directory | Paths in permission requests and path-like arguments | Boundary |
| Protected paths | Strings in tool arguments only | Tripwire |

The protected-path check inspects tool arguments only. It is a tripwire, not a security
barrier: it cannot see indirect access, such as a script that builds a path at run
time. Encrypted content remains the real protection.

## Usage and failures

- Every `result` carries `tokens` summed over all `assistant.usage` events of the turn
  (`total` = input + output + cacheRead + cacheWrite; reasoning is not added), or
  `tokensUnknown: true` when none arrived. `cost` is never set.
- A failed turn ends with one `result` with `isError: true` and a `failure`, classified
  only from structured error fields (never the message): `auth`, `quota_exhausted`,
  `rate_limited` (with `retryAfterMs` when the SDK gives a valid delay),
  `misconfigured`, else `unknown`. Request-too-large (HTTP 413) maps to `unknown` with
  the code in `evidence`; a failed `send()` maps to `transient` with evidence
  `stream_ended_without_result`. Cancelled turns have no `failure`.

## Structured output

- `outputFormat` on `session/new` (`json_schema`) applies to every prompt of that session,
  including resumed ones. The schema is passed to Copilot as `response_schema`, and the
  response is always validated locally with `jsonschema` (best-effort: the SDK option is
  experimental). The text must be exactly one JSON value; code fences or surrounding prose
  are not stripped.
- A conforming response puts the parsed value in `structuredOutput` on the `result`.
- Anything else (`not_json`, `empty`, `schema_violation`, or an invalid schema) ends with
  `isError: true`, `failure.class: schema_unmet`, evidence `schema_unmet;reason=<reason>`
  and no `structuredOutput`; evidence never contains response, schema or prompt text. An
  invalid schema makes no Copilot call. The provider never retries or re-prompts.
- Other failures and cancellation are reported unchanged without validation. Without
  `outputFormat` nothing changes.

## Contract pin

Message shapes come from the Archon contract schema at release tag `v0.20.2`
(protocol 8), stored in `contract/` (see `contract/PIN.md`). Pydantic models are
generated from it and committed; never edit `src/archon_copilot/contract_models.py`.
Regenerate after changing the pin (expect no diff otherwise):

```powershell
uv run python scripts/regen_contract_models.py
git diff --exit-code src/archon_copilot/contract_models.py
```

## First release definition of done

Announce a release only when all of these hold:

- [x] The SDLC workflow completes one real task on a scratch repository.
- [x] A configured protected path read is denied and the denial is logged.
- [x] Conformance (in-process and against the executable) and smoke are green on Windows and Linux.
- [x] The secret scan (`scripts/scan_logs_for_secrets.py`) is clean.

## Development

```powershell
uv sync --all-groups
uv run ruff check src tests scripts
uv run mypy src
uv run pytest
```

### Conformance harness

Needs [Bun](https://bun.sh). The contract package is not on npm, so `setup` checks out
the pinned tag into `conformance/.archon`:

```powershell
cd conformance
bun run setup
bun install
bun test
```
