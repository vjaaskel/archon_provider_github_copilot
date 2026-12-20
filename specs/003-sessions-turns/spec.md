# Feature Specification: Sessions, Streaming Turns and Cancellation

**Feature Branch**: `003-sessions-turns`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "Let Archon run prompt and command workflow nodes on GitHub Copilot. When Archon opens a session, the provider creates a Copilot session in the requested working directory with the chosen model, reasoning effort, environment and an appended system prompt. When Archon sends a prompt, the provider streams the assistant's text, reasoning, tool calls, sub-tasks, compaction events and warnings back as Archon chunks, keeps Archon's idle watchdog alive during long tool runs, and ends each turn with exactly one result followed by a settled signal once no work remains. Every tool call opened is closed exactly once. When Archon cancels a turn, the provider aborts it promptly, closes open tool calls as cancelled and does not signal settled." (Source: `.github/exploration/archon-provider-copilot-spec-03-sessions-turns.md`)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run a prompt turn and stream its progress (Priority: P1)

An Archon operator runs a prompt node on `github-copilot`. Archon opens a session for a working directory, sends a prompt, and watches the assistant's text, reasoning and tool activity arrive live. The turn ends with one final result and then a signal that no work remains.

**Why this priority**: This is the core value of the provider; without a working turn no workflow node can run on Copilot.

**Independent Test**: Replay a recorded event stream for a prompt that writes a file in the working directory through a fake Copilot session, and assert the chunk sequence, a single result and a single settled signal.

**Acceptance Scenarios**:

1. **Given** Archon opens a session with a working directory, model, reasoning effort, environment and system prompt text, **When** the session is created, **Then** the Copilot session uses that directory, model, effort and environment, with streaming on and the system prompt appended to (never replacing) the default.
2. **Given** an open session, **When** Archon sends a prompt, **Then** assistant text, reasoning text, tool calls, sub-tasks, compaction events and warnings are delivered as the matching Archon chunks in the order they occurred.
3. **Given** a turn that completes normally, **When** Copilot reports the session idle, **Then** the provider emits exactly one result (final text, session id, error flag) followed by one settled signal.
4. **Given** one Archon session, **When** it is used for several turns, **Then** all turns run on the same single Copilot session.

---

### User Story 2 - Tool calls are always closed exactly once (Priority: P1)

An operator relies on Archon's tool-call display and bookkeeping. Every tool call that opens is closed exactly once, whatever happens to the turn.

**Why this priority**: Unclosed or double-closed tool calls corrupt Archon's state and the operator's view of what the agent did.

**Independent Test**: Replay streams with normal completion, missing completion events, duplicate completion events and abnormal turn ends, and assert one closing update per tool call.

**Acceptance Scenarios**:

1. **Given** a tool call starts and completes, **When** the turn runs, **Then** exactly one closing update is emitted for that tool call id.
2. **Given** a tool call is still open when the turn goes idle, **When** the turn ends, **Then** it is closed before the result is emitted.
3. **Given** a duplicate completion event for the same tool call id, **When** it arrives, **Then** no second closing update is emitted.

---

### User Story 3 - Long tool runs do not trip the idle watchdog (Priority: P2)

An operator runs a node whose tool, such as a long shell command, is silent or slow for a long time. Archon must not mistake the quiet period for a hang.

**Why this priority**: A false idle timeout kills valid long-running work, but it only affects long tool runs, so it ranks below the core turn flow.

**Independent Test**: Replay a stream with a long shell command producing periodic progress or output and assert heartbeat activity throughout the run.

**Acceptance Scenarios**:

1. **Given** a tool emits progress or shell output, **When** each event arrives, **Then** a tool-call update and a heartbeat are sent to Archon.
2. **Given** a tool call whose shell output was seen recently, **When** the turn goes idle, **Then** the provider does not emit settled while that work is counted as still active.

---

### User Story 4 - Cancel a running turn (Priority: P1)

An operator or Archon cancels a turn in progress. The turn stops promptly, nothing is left running and Archon is not told that the work has settled.

**Why this priority**: Cancellation is a safety requirement for unattended runs and must not leave stray processes or inconsistent state.

**Independent Test**: Start a turn that spawns a descendant process, cancel mid-turn, and assert the turn stops, the process is gone, open tool calls are closed as cancelled and no settled signal is emitted.

**Acceptance Scenarios**:

1. **Given** a turn in progress, **When** Archon cancels it, **Then** the Copilot turn is aborted promptly.
2. **Given** open tool calls at cancellation, **When** the turn is aborted, **Then** each is closed exactly once with a cancelled status.
3. **Given** a cancelled turn, **When** it ends, **Then** no settled signal is emitted.
4. **Given** a tool that spawned descendant processes, **When** the turn is cancelled, **Then** those processes are terminated.

---

### Edge Cases

- A turn ends in error (session error or failed prompt): the result carries the error flag and open tool calls are still closed once.
- Cancel arrives when no turn is running, or twice for the same turn: no error and no duplicate closing updates.
- Cancel arrives after the turn already went idle: the already-emitted result stands and no further chunks are produced.
- The assistant produces no final message: the result carries empty text rather than failing.
- An event of an unrecognised kind arrives: it is ignored without ending the turn.
- Shell output arrives for a tool call after its completion: it is ignored.
- A prompt is sent for an unknown session id: the request fails with a protocol error rather than creating a session implicitly.
- Tool permission requests arrive before the permission feature exists: they are handled conservatively, never by blanket approval.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The provider MUST create exactly one Copilot session per Archon session, in the requested working directory, with the requested model, reasoning effort and environment, and with streaming enabled.
- **FR-002**: The provider MUST append the supplied system prompt text to the default system message and MUST NOT replace it.
- **FR-003**: The provider MUST run each prompt as a cancellable turn and deliver progress to Archon as chunk notifications tagged with the session id.
- **FR-004**: The provider MUST map assistant text deltas, reasoning deltas, tool call start, tool progress and shell output, tool completion, sub-task start/completion/failure, compaction start/completion and session warnings to their corresponding Archon chunk kinds, using the field names defined by the pinned Archon contract.
- **FR-005**: The provider MUST accumulate the final assistant text for use in the turn result.
- **FR-006**: The provider MUST emit a heartbeat whenever tool progress or shell output arrives, so Archon's idle watchdog does not fire during long tool runs.
- **FR-007**: The provider MUST end each turn by waiting for the session to go idle, closing any open tool calls, emitting exactly one result (text, session id, error flag), and then emitting settled only when no observed work remains.
- **FR-008**: The provider MUST treat a tool call with recent shell output as active work when deciding whether to emit settled.
- **FR-009**: The provider MUST close every opened tool call with exactly one terminal update, including on error, abort and cancellation.
- **FR-010**: On cancellation the provider MUST abort the Copilot turn promptly, close open tool calls as cancelled, terminate descendant processes spawned by tools, and MUST NOT emit settled.
- **FR-011**: The provider MUST handle tool permission requests with a conservative handler and MUST NOT approve all requests blindly.
- **FR-012**: The provider MUST declare only the capabilities it enforces in this feature: environment injection, effort control, stop reason and resolved model where mapped, and background work as unobserved.
- **FR-013**: The provider MUST NOT write anything other than protocol messages to standard output while streaming, and MUST NOT log credentials or user prompt text.
- **FR-014**: Usage totals, failure classification, session resume, structured output, permission policy, MCP, skills, plugins, hooks, sub-agent definitions, tool restrictions and tool-call requests to the host are out of scope for this feature.

### Key Entities

- **Archon session**: A conversation opened by Archon with a working directory, model, reasoning effort, environment and system prompt text; maps one-to-one to a Copilot session.
- **Turn**: One prompt-to-result exchange within a session; cancellable; ends in a result and, unless cancelled or still busy, a settled signal.
- **Chunk**: A streamed unit of progress sent to Archon (message text, thought text, tool call, tool call update, sub-task, compaction, warning, result, settled, heartbeat).
- **Tool call**: A single tool invocation identified by a call id; opened once and closed exactly once as completed, failed or cancelled.
- **Observed work**: Activity the provider can see that means the turn is not truly finished, such as a tool call with recent shell output.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A prompt that writes a file in the working directory yields streamed text and tool activity and ends with exactly one result followed by exactly one settled signal in 100% of recorded scenarios.
- **SC-002**: In 100% of replayed scenarios (normal, error, duplicate-event, abort, cancel) every opened tool call has exactly one closing update.
- **SC-003**: A shell command running for at least 10 minutes with periodic output never triggers Archon's idle timeout.
- **SC-004**: After cancellation, the turn stops streaming within 2 seconds, no descendant processes remain, and no settled signal is sent.
- **SC-005**: The turn and cancellation conformance cases pass both in-process and against the built executable on Windows and Linux, including with real descendant processes.
- **SC-006**: Operators can follow a turn's text, reasoning, tool and sub-task activity live, with no chunk delivered out of the order in which Copilot produced it.

## Assumptions

- Spec 001 (handshake) and spec 002 (credentials and models) are in place, so the provider already connects, advertises capabilities and knows the model list.
- The Archon contract version pinned by the project defines the chunk kinds, field names and cancelled status used here; event kind names from the Copilot SDK are verified against its documented event types during planning.
- One provider process serves one Archon connection.
- Permission policy proper (feature 07) arrives later; until then a conservative handler stands in.
- It is not yet known whether Copilot's idle signal waits for background terminal commands, so background work stays declared as unobserved.
- Timing targets (2 seconds for cancellation, 10 minutes for long runs) are reasonable defaults and may be tuned in planning.
- Reference behaviour is taken from Archon's existing Claude and Codex stream handling and the removed bundled Copilot provider.
