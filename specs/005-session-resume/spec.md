# Feature Specification: Session resume

**Feature Branch**: `005-session-resume`

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "spec 05 — Let Archon continue an earlier Copilot conversation. Every turn result carries the Copilot session id. When Archon asks to resume a session, the provider resumes that Copilot session; if Copilot rejects it before any model work, the provider reports 'session not found' so Archon can start fresh. Session fork is not supported and is not declared."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Continue an earlier conversation (Priority: P1)

A workflow author has a workflow whose later steps should continue the conversation of an earlier Copilot step. Each completed turn reports the Copilot session id; when Archon asks to resume that id, the provider continues the same conversation so the model remembers what was said before.

**Why this priority**: Resume is the whole purpose of the feature and enables multi-step workflows that share context.

**Independent Test**: Run a turn that states a fact, capture the session id from its result, run a second turn resuming that id that asks about the fact, and verify the answer reflects the first turn.

**Acceptance Scenarios**:

1. **Given** any completed turn, **When** its result is produced, **Then** the result carries the Copilot session id used for that turn.
2. **Given** a session id from an earlier turn, **When** Archon requests a turn resuming that session, **Then** the model has access to the content of the earlier turn.
3. **Given** a resumed turn, **When** it completes, **Then** its result carries the session id of the resumed conversation so it can be resumed again.
4. **Given** a resumed turn, **When** the turn runs, **Then** streaming, usage reporting, failures and cancellation behave as for a fresh turn.

---

### User Story 2 - Recover when the session no longer exists (Priority: P1)

When the session id Archon asks to resume is unknown to Copilot (expired, deleted, or from another account or machine), the provider tells Archon clearly that the session was not found, without spending any model work, so Archon can start a fresh session instead of failing the workflow.

**Why this priority**: Stale session ids are routine; without a distinct signal, workflows would fail instead of recovering.

**Independent Test**: Request a resume of a session id that does not exist and verify the result is flagged "session not found" and no model call occurred.

**Acceptance Scenarios**:

1. **Given** an unknown session id, **When** Archon requests a resume, **Then** the provider reports "session not found" and performs no model call.
2. **Given** a session-not-found result, **When** Archon starts a fresh turn without a resume id, **Then** the turn proceeds normally and returns a new session id.
3. **Given** a resume that fails for any reason other than the session being missing (for example authentication or quota), **When** the turn fails, **Then** it is reported with its own typed failure and is not flagged "session not found".
4. **Given** a resume rejected after model work has begun, **When** the turn fails, **Then** it is not reported as "session not found".

---

### User Story 3 - Honest capability declaration (Priority: P2)

Archon decides which features to offer based on what the provider declares. The provider declares that it supports session resume and does not declare session fork, so Archon never asks the provider to branch a conversation.

**Why this priority**: Declaring only what is enforced prevents Archon from relying on unsupported behaviour.

**Independent Test**: Inspect the capabilities reported at handshake and verify resume is declared and fork is not.

**Acceptance Scenarios**:

1. **Given** the provider handshake, **When** capabilities are reported, **Then** session resume is declared as supported.
2. **Given** the provider handshake, **When** capabilities are reported, **Then** session fork is not declared.
3. **Given** a request that asks for a fork despite the declaration, **When** the provider handles it, **Then** the request is not silently treated as a resume of the source session.

---

### Edge Cases

- A resume id that is empty or malformed is treated as an unknown session (session not found), not a crash.
- A resume request combined with a model, working directory or other settings that differ from the original session: the resumed turn uses the settings of the current request, and the conversation history is retained.
- The same session id resumed twice in sequence continues the conversation each time; concurrent resumes of one id are not required to be supported.
- Cancellation of a resumed turn leaves the session resumable afterwards.
- No session id or prompt text is written to stdout outside the protocol, and prompt text is never logged.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Every turn result, successful or failed, MUST carry the Copilot session id of the conversation it ran in, when one exists.
- **FR-002**: When Archon requests a turn with a resume session id, the provider MUST continue that Copilot conversation rather than start a new one.
- **FR-003**: A resumed turn MUST give the model access to the earlier conversation content.
- **FR-004**: When Copilot rejects a resume because the session is unknown, before any model work is done, the provider MUST report the turn as "session not found" and MUST NOT make any model call.
- **FR-005**: Only unknown-session rejections before model work MAY be reported as "session not found"; all other failures MUST use their own typed failure classes.
- **FR-006**: The "session not found" signal MUST be derived from Copilot's structured error information, not from message text.
- **FR-007**: A turn started without a resume id after a "session not found" result MUST behave as a normal fresh turn.
- **FR-008**: The provider MUST declare session resume as supported and MUST NOT declare session fork.
- **FR-009**: Resumed turns MUST support the same streaming, usage reporting, typed failures and cancellation as fresh turns.
- **FR-010**: The provider MUST NOT log prompt text or credentials while resuming, and MUST keep protocol output free of non-protocol content.
- **FR-011**: Resume behaviour MUST be covered by automated tests, including the resume conformance cases, that pass on Windows.

### Key Entities

- **Session id**: The identifier Copilot assigns to a conversation, reported in every turn result and supplied by Archon to resume it.
- **Resume request**: A turn request that names a session id to continue.
- **Session-not-found result**: A distinct failed-turn outcome telling Archon the named session does not exist so it can start fresh.
- **Capability declaration**: The handshake statement of supported features; includes resume, excludes fork.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In a two-turn test, 100% of resumed turns correctly recall content stated in the first turn.
- **SC-002**: 100% of resume requests for unknown session ids are reported as "session not found" with zero model calls made.
- **SC-003**: 100% of non-missing-session failures on resume are reported with their own failure class and never as "session not found".
- **SC-004**: Every turn result in the test suite carries a session id.
- **SC-005**: The handshake declares resume and not fork in 100% of runs.
- **SC-006**: All resume conformance cases pass on Windows, and the end-to-end smoke workflow can resume a session.

## Assumptions

- Depends on spec 03 (sessions, streaming turns and cancellation) for turn execution, and on specs 01–02 for handshake and credentials.
- Session fork, session migration between machines or accounts, and session listing or deletion are out of scope.
- Whether the session id is also emitted as a separate early event before the result is optional and decided at planning; the result always carries it.
- Copilot retains sessions locally for as long as its own retention allows; the provider does not add its own persistence.
- Settings of the current request take precedence on resume; the provider does not attempt to restore settings from the original session.
- The end-to-end smoke workflow itself belongs to spec 08; this feature only ensures resume works for it.
