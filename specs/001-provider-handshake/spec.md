# Feature Specification: Provider Handshake and Wire Protocol

**Feature Branch**: `001-provider-handshake`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "handshake" — Build the foundation of an Archon community provider plugin named `github-copilot` that will run Archon workflow nodes on GitHub Copilot. Archon starts the plugin as a child process and talks to it over stdio with newline-delimited JSON-RPC. In this feature the plugin must connect, answer `initialize` with a valid provider descriptor declaring minimal capabilities, reject unknown methods and malformed requests with the correct errors, ignore unknown notifications, send structured logs, and exit promptly when stdin closes. Running prompts is out of scope. (Source: `.github/exploration/archon-provider-copilot-spec-01-handshake.md`)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Archon connects and discovers the provider (Priority: P1)

An Archon operator registers the `github-copilot` provider plugin. Archon launches the plugin, sends `initialize`, and receives a provider descriptor identifying the provider, its version, its minimal capabilities and its configuration options. Archon accepts the provider as valid.

**Why this priority**: Without a successful handshake no later capability (credentials, sessions, prompts) can exist. It is the minimum viable plugin.

**Independent Test**: Run the Archon conformance harness against the built plugin executable; the handshake cases pass and the descriptor validates against the pinned Archon contract schema.

**Acceptance Scenarios**:

1. **Given** the plugin executable is started by Archon, **When** Archon sends a valid `initialize` request, **Then** the plugin replies with a successful response using ACP version 1 and a descriptor whose provider id is `github-copilot`.
2. **Given** the descriptor is returned, **When** it is validated against the pinned Archon contract schema, **Then** it validates and its protocol number equals the pinned `PROVIDER_PLUGIN_PROTOCOL`.
3. **Given** the descriptor is returned, **When** an operator inspects it, **Then** it declares only the minimal capabilities, a credentials placeholder, and configuration options for model, reasoning effort, CLI path and protected paths.

---

### User Story 2 - Malformed and unsupported traffic is handled predictably (Priority: P2)

Archon (or a misbehaving client) sends unknown methods, requests with unknown fields, or notifications the plugin does not know. The plugin responds with the standard JSON-RPC errors or silently ignores notifications, and keeps running.

**Why this priority**: Protocol robustness lets Archon evolve without breaking the plugin and makes failures diagnosable.

**Independent Test**: Send each error case over stdio and assert the exact error code or absence of output.

**Acceptance Scenarios**:

1. **Given** a connected plugin, **When** a request with an unknown method arrives, **Then** it replies with error `-32601` and the same request id.
2. **Given** a connected plugin, **When** a request contains unknown fields, **Then** it replies with error `-32602`.
3. **Given** a connected plugin, **When** an unknown notification arrives, **Then** no output is produced and the plugin keeps running.
4. **Given** a connected plugin, **When** a line is not valid JSON or exceeds the maximum line size, **Then** the plugin responds with the appropriate JSON-RPC error without crashing or corrupting later messages.

---

### User Story 3 - Clean stdout and structured logging (Priority: P2)

An operator diagnosing the plugin sees structured log entries delivered to Archon, while the plugin's standard output carries nothing except well-formed JSON-RPC messages, even when startup fails.

**Why this priority**: Any stray output on stdout breaks the protocol stream; logs are the only supported diagnostic channel.

**Independent Test**: Capture stdout during normal runs and failing startups and verify every line is a valid JSON-RPC message; trigger a log and verify its shape.

**Acceptance Scenarios**:

1. **Given** the plugin has something to report, **When** it emits a log, **Then** the log notification carries a level, a message and bindings whose values are from the allowed set.
2. **Given** a startup failure, **When** the plugin exits, **Then** stdout contains no non-JSON-RPC text.
3. **Given** any log or error output, **When** inspected, **Then** it contains no credentials or user prompt text.

---

### User Story 4 - Prompt shutdown when Archon disconnects (Priority: P3)

When Archon closes the plugin's input stream, the plugin exits promptly without leaving orphaned processes.

**Why this priority**: Prevents leaked processes, especially on the primary developer platform (Windows).

**Independent Test**: Start the plugin, close stdin, and measure time to process exit on Windows and Linux.

**Acceptance Scenarios**:

1. **Given** a running plugin, **When** stdin is closed, **Then** the process exits with success within 2 seconds on Windows and Linux.

---

### Edge Cases

- A message line at exactly the 16 MiB limit is accepted; one byte over is rejected as an error without consuming following messages.
- Multi-byte UTF-8 characters split across read boundaries are decoded correctly.
- Blank lines between messages are ignored.
- A request arrives before `initialize`.
- `initialize` is sent more than once.
- Archon requests a different ACP version than 1.
- Concurrent outgoing messages (response and log) never interleave on one line.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The plugin MUST be launchable by Archon as a child process using the executable name `archon-provider-github-copilot`.
- **FR-002**: The plugin MUST communicate over stdio using UTF-8, one JSON-RPC message per line, with a maximum message size of 16 MiB excluding the newline.
- **FR-003**: Outgoing messages MUST be written by a single serialized writer and flushed after each message, with no interleaving.
- **FR-004**: The plugin MUST answer `initialize` with ACP version 1 and a provider descriptor (protocol number, id `github-copilot`, display name, version, minimal capabilities, credentials placeholder, configuration schema for `model`, `reasoningEffort`, `cliPath`, `protectedPaths`) in the Archon extension metadata of the agent capabilities.
- **FR-005**: The descriptor MUST validate against the Archon contract schema pinned at the installed Archon release tag, and its protocol number MUST equal the pinned `PROVIDER_PLUGIN_PROTOCOL`.
- **FR-006**: The plugin MUST declare only capabilities it enforces and for which conformance cases pass; in this feature, only minimal capabilities.
- **FR-007**: The plugin MUST reply `-32601` to requests with an unknown method and `-32602` to requests with unknown fields, and MUST ignore unknown notifications without output.
- **FR-008**: The plugin MUST return JSON-RPC errors for unparseable or oversized messages and continue processing subsequent messages.
- **FR-009**: The plugin MUST emit structured logs via the `_archon/log` notification with `level`, `msg` and enum-valued `bindings`.
- **FR-010**: Standard output MUST contain only JSON-RPC messages, including on startup failure; diagnostics go to logs or standard error.
- **FR-011**: The plugin MUST NOT log credentials or user prompt text.
- **FR-012**: The plugin MUST exit promptly when stdin closes.
- **FR-013**: The project MUST provide a committed, regenerable set of contract models derived from the pinned Archon schema, with a documented regeneration command.
- **FR-014**: The project MUST provide a conformance harness runnable against the built executable, covering the handshake cases.
- **FR-015**: Behavior MUST be verified on both Windows and Linux; Windows is the primary developer platform.

### Key Entities

- **Provider descriptor**: Identity (id, display name, version), protocol number, declared capabilities, credentials placeholder and configuration schema returned during `initialize`.
- **JSON-RPC message**: A request, response, error or notification line exchanged with Archon.
- **Log entry**: A structured notification with level, message and enum-valued bindings.
- **Pinned contract schema**: The Archon-published schema at the installed release tag, the source of truth for message shapes and protocol number.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The pinned Archon release connects to the plugin and accepts the descriptor on the first attempt, with 100% of handshake conformance cases passing.
- **SC-002**: 100% of defined error cases (unknown method, unknown fields, malformed line, oversized line) return the specified error; 100% of unknown notifications produce no output.
- **SC-003**: In every tested run, including startup failures, 100% of stdout lines are valid JSON-RPC messages.
- **SC-004**: The process exits within 2 seconds of stdin closing on both Windows and Linux.
- **SC-005**: A maintainer can regenerate the contract models from the pinned schema with a single documented command and obtain no unexpected diff.

## Assumptions

- Package name and runtime version follow this repository (`archon_copilot`, Python 3.14) rather than the brief's `archon_provider_github_copilot` / 3.11+; confirm before planning.
- The provider id `github-copilot` is accepted by Archon; to be verified before it is fixed.
- The Copilot SDK dependency is pinned (official package name to be verified), but is not exercised by this feature.
- Out of scope: credentials, model listing, sessions, prompts, and packaging for release.
- Archon release tag is the single source of truth for message shapes; the `dev` branch is never consulted.
- Maintenance ownership across Archon protocol bumps is not decided here.
