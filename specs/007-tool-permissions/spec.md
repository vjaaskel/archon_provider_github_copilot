# Feature Specification: Tool permissions and protected paths

**Feature Branch**: `007-tool-permissions`

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "spec 07 — Archon runs Copilot unattended, so tool permissions cannot prompt a person. The provider decides each tool call itself: file tools outside the session's working directory are denied, any tool call whose arguments match a configured protected path pattern (for example `inventories/**/hosts*`) is denied, and every denial is logged. The provider loads no ambient Copilot configuration, skills or MCP servers. The protected-path check is a tripwire on tool arguments, not a security barrier; encrypted content remains the real protection."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Keep file access inside the working directory (Priority: P1)

A workflow author runs a node unattended on Copilot. The node must be able to read and write files in the repository it was started in, but must never touch files elsewhere on the machine, even if the model asks to.

**Why this priority**: With no person to approve tool calls, this boundary is the baseline safety guarantee for every unattended run.

**Independent Test**: Run a turn whose tool calls target one path inside and one path outside the working directory; verify the inside call is allowed and the outside call is denied.

**Acceptance Scenarios**:

1. **Given** a session with a working directory, **When** Copilot requests a file tool on a path inside it, **Then** the call is allowed.
2. **Given** a session with a working directory, **When** Copilot requests a file tool on a path outside it, **Then** the call is denied.
3. **Given** a path that uses `..` segments, a different letter case, mixed separators, or a symbolic link to resolve outside the working directory, **When** Copilot requests a file tool on it, **Then** the decision is based on the real resolved location, so such paths cannot escape the boundary.
4. **Given** a denied call, **When** the model receives the outcome, **Then** it learns the call was denied and the turn continues without hanging.

---

### User Story 2 - Block protected paths (Priority: P1)

A platform owner lists protected path patterns (for example `inventories/**/hosts*`) in the provider configuration. Any tool call whose arguments match one of them must be refused, so every Archon run on Copilot has the same protected-content check.

**Why this priority**: Gives every run a consistent tripwire for sensitive content; equal in importance to the directory boundary.

**Independent Test**: Configure a protected pattern, then request a read of a matching file and of a non-matching file; verify only the matching call is denied.

**Acceptance Scenarios**:

1. **Given** a protected pattern and a tool call reading a matching file, **When** the call is evaluated, **Then** it is denied.
2. **Given** a protected pattern and a tool call whose arguments (for example a shell command) mention a matching path, **When** the call is evaluated, **Then** it is denied.
3. **Given** a tool call that matches no protected pattern and stays inside the working directory, **When** it is evaluated, **Then** it is allowed.
4. **Given** no protected patterns configured, **When** calls are evaluated, **Then** only the working-directory rule applies.
5. **Given** patterns written with either path separator style, **When** matching runs on Windows, **Then** they match the same paths regardless of separator and letter case.

---

### User Story 3 - Audit every denial without leaking secrets (Priority: P1)

An operator reviewing an unattended run needs to see every time a tool call was refused and why, without the log exposing secrets or user text.

**Why this priority**: Unattended safety is only trustworthy if refusals are visible.

**Independent Test**: Trigger one denial of each kind and verify one log entry per denial, identifying the tool and the reason, with no file contents, credentials or prompt text.

**Acceptance Scenarios**:

1. **Given** a call denied for being outside the working directory, **When** the denial occurs, **Then** exactly one log entry is emitted through the provider log channel stating the tool and the reason.
2. **Given** a call denied for matching a protected pattern, **When** the denial occurs, **Then** exactly one log entry is emitted stating the tool, the reason and which pattern matched.
3. **Given** any denial, **When** the log entry is inspected, **Then** it contains no credentials, file contents or user prompt text, and nothing is written to standard output.

---

### User Story 4 - Start every session clean of ambient configuration (Priority: P2)

A workflow node must behave the same on every machine and repository. The provider must not pick up Copilot instructions, skills or MCP servers that happen to exist in the repository or the user's environment.

**Why this priority**: Matches Archon's rule that nodes start without ambient skills, plugins or MCP servers; important but independent of the permission decisions.

**Independent Test**: Start a session in a repository containing Copilot instructions, skills and MCP configuration; verify none are loaded or available to the model.

**Acceptance Scenarios**:

1. **Given** a repository with Copilot instructions, skills and MCP server configuration, **When** a session starts, **Then** none of them are loaded.
2. **Given** such a repository, **When** the model lists its available tools, **Then** no tools from ambient MCP servers or skills appear.

---

### Edge Cases

- A tool call with no path-like arguments (for example a pure text request): allowed, since neither rule applies.
- A tool call with several path arguments where only one is outside the working directory or protected: denied.
- A relative path: resolved against the session working directory before any decision.
- A path that does not exist yet (a write creating a new file): judged by where it would be created; inside is allowed.
- A path on another drive or a UNC path on Windows: treated as outside the working directory and denied.
- A malformed or unparseable argument: denied with a logged reason rather than allowed by default.
- A protected pattern that is itself invalid: the configuration is rejected as a configuration error instead of being silently ignored.
- A permission request that is not covered by any rule: denied by default, never approved by default.
- Content hidden from the arguments (for example a script that reads a protected file indirectly): not detected; this is a known limit of the tripwire.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The provider MUST decide every Copilot permission request itself, without prompting a person, and MUST NOT approve requests blanket-style.
- **FR-002**: The provider MUST deny file tool calls whose target resolves outside the session's working directory, and MUST allow those inside it unless another rule denies them.
- **FR-003**: Before judging a path, the provider MUST normalize it: resolve relative paths against the working directory, collapse `..` segments, unify separators, compare case-insensitively on Windows, and resolve symbolic links.
- **FR-004**: The provider MUST accept a configured list of protected path patterns and MUST deny any tool call whose arguments match one of them.
- **FR-005**: Protected-path matching MUST apply to all tool calls, not only file tools, by examining the call's arguments, and MUST support glob patterns such as `inventories/**/hosts*`.
- **FR-006**: The provider MUST deny any permission request or call that no rule explicitly allows or that it cannot evaluate.
- **FR-007**: The provider MUST log every denial through the Archon provider log channel, identifying the tool and the denial reason (outside working directory, protected path, or unevaluable), and MUST emit exactly one entry per denial.
- **FR-008**: Denial log entries MUST NOT contain credentials, file contents or user prompt text, and MUST NOT be written to standard output.
- **FR-009**: A denied call MUST return a refusal to Copilot that lets the turn continue; it MUST NOT abort the turn or leave a tool call open.
- **FR-010**: The provider MUST NOT load repository-level or user-level Copilot instructions, skills or MCP servers, and MUST NOT expose tools from them.
- **FR-011**: The provider MUST reject an invalid protected path pattern as a configuration error at startup of the session.
- **FR-012**: The provider MUST NOT declare capabilities for skills, MCP servers, hooks, or tool allow and deny lists, because these are out of scope here.
- **FR-013**: The provider's documentation MUST state that the protected-path check inspects tool arguments only, is a tripwire and not a security barrier, and that encrypted content remains the real protection.

### Key Entities

- **Working directory**: The directory a session was started in; the boundary for file tool access.
- **Protected path pattern**: A configured glob that marks paths whose access by any tool call must be refused.
- **Tool call decision**: The allow or deny outcome for one tool call, with a reason when denied.
- **Denial log entry**: A secret-free record of one denial: tool name, reason, and matched pattern where relevant.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of file tool calls targeting paths outside the working directory are denied across the test cases, including `..`, case, separator, symbolic link, other-drive and UNC variants.
- **SC-002**: 100% of tool calls whose arguments match a configured protected pattern are denied, and 0% of non-matching in-directory calls are wrongly denied.
- **SC-003**: Every denial produces exactly one log entry, and 0 entries contain credentials, file contents or prompt text.
- **SC-004**: In a repository with Copilot instructions, skills and MCP configuration, 0 of them are loaded in a session.
- **SC-005**: No unattended turn ever stalls waiting for a permission answer.
- **SC-006**: All permission and protected-path test cases pass on Windows.

## Assumptions

- Depends on spec 03 (sessions and turns): the session working directory and the turn lifecycle already exist and are reused.
- The protected path list is a provider configuration option, defaulting to empty; its exact name is taken from the provider configuration schema.
- Whether repository `AGENTS.md` and Copilot instructions should eventually load is an open question and is out of scope; this spec loads none, and any change is a follow-up decision under a future settings-source feature.
- Tool allow and deny lists, settings sources, skills and MCP support are later phases and out of scope.
- Argument-based matching is best effort; indirect access that does not appear in tool arguments is not detected, and encrypted content is the real protection.
- The denial log channel and its no-secrets rule are those defined by spec 01 and the project constitution.
- Windows is the primary developer platform; all tests must pass there.
