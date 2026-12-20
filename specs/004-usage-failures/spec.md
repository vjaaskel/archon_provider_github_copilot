# Feature Specification: Token usage and typed failures

**Feature Branch**: `004-usage-failures`

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "spec 04 — Make every Copilot turn report token usage and, when it fails, a typed failure Archon can act on. The provider sums Copilot's per-call usage into the turn result (input, output, reasoning, cache read and cache write tokens) and never reports a USD cost, because Copilot's cost is a billing multiplier. Failures are classified from Copilot's structured error fields, never from message text: authentication, quota, rate limit (with retry delay when known), request too large, stream ended without a result, misconfiguration, and unknown."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See token usage for every turn (Priority: P1)

A workflow author running Archon steps through the Copilot provider wants each completed turn to report how many tokens it consumed, so they can monitor and compare consumption across providers. A single turn may involve several model calls (for example, tool use loops); the reported figures must cover the whole turn.

**Why this priority**: Usage reporting is required on every turn and is the baseline value of this feature; failures are secondary.

**Independent Test**: Run a turn that causes several model calls and verify the final result carries token counts equal to the sum across all calls, and no monetary cost.

**Acceptance Scenarios**:

1. **Given** a turn that makes multiple model calls, **When** the turn completes, **Then** the result reports input, output, reasoning, cache-read and cache-write token totals equal to the sum across all calls.
2. **Given** a model call that omits some token categories, **When** the turn completes, **Then** missing categories count as zero and do not break the totals.
3. **Given** any turn, successful or failed, **When** the result is produced, **Then** it never includes a USD cost.
4. **Given** a turn that failed after some model calls had completed, **When** the failed result is produced, **Then** it still reports the usage accumulated up to the failure.

---

### User Story 2 - Receive an actionable typed failure (Priority: P1)

When a turn fails, the Archon engine needs to know why in a machine-readable way so it can decide whether to retry, wait, prompt for re-authentication, or stop. The provider reports the failed turn as an error result with a typed failure class derived from Copilot's structured error information.

**Why this priority**: Without typed failures the engine cannot act correctly on errors; it is equal in importance to usage reporting.

**Independent Test**: Feed each recorded Copilot error signal into the provider and verify each produces the expected failure class in an error result.

**Acceptance Scenarios**:

1. **Given** an authentication error with no-account code, **When** the turn fails, **Then** the result is an error with the authentication failure class.
2. **Given** a quota error, **When** the turn fails, **Then** the result is an error with the quota-exhausted failure class.
3. **Given** a rate-limit error that includes a retry delay, **When** the turn fails, **Then** the failure is the rate-limit class and carries the retry delay in milliseconds.
4. **Given** a rate-limit error without a retry delay, **When** the turn fails, **Then** the failure is the rate-limit class with no retry delay.
5. **Given** an error whose code indicates the request was too large, **When** the turn fails, **Then** the failure is the request-size/context class.
6. **Given** an event stream that ends without the turn finishing normally, **When** the stream closes, **Then** the failure is "stream ended without result".
7. **Given** a configuration or startup error, **When** the turn cannot start, **Then** the failure is the misconfigured class.
8. **Given** any error not matching a known signal, **When** the turn fails, **Then** the failure is the unknown class.

---

### User Story 3 - Honest capability declaration (Priority: P2)

Archon decides what to show and enforce based on declared provider capabilities. The provider declares that it reports token usage and does not declare cost reporting or spend limits.

**Why this priority**: Prevents Archon from expecting data the provider cannot supply, but depends on stories 1 and 2 being in place.

**Independent Test**: Read the declared capabilities and run the failure and usage conformance cases.

**Acceptance Scenarios**:

1. **Given** the provider handshake, **When** capabilities are read, **Then** token reporting is declared and cost reporting and spend limit are not.
2. **Given** the failure conformance cases, **When** they are run, **Then** they all pass.

---

### Edge Cases

- A turn is cancelled by the user: it is not reported as a failure of an unknown class; existing cancellation behaviour is preserved.
- An error's message text resembles a known class (for example, mentions "quota") but its structured fields do not: it MUST be classified from structured fields only, so it falls to unknown.
- Both an error signal and a missing-completion condition occur in the same turn: the specific error classification takes precedence over "stream ended without result".
- A usage report arrives with zero or absent token fields: the totals remain valid numbers.
- A rate-limit error carries an invalid (negative or non-numeric) retry delay: the delay is omitted rather than reported.
- Error details must not leak credentials or user prompt text into results or logs.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The provider MUST sum the per-call usage of every model call within a turn into a single turn usage total covering input, output, reasoning, cache-read and cache-write tokens.
- **FR-002**: The provider MUST include the usage total in the turn's final result, for both successful and failed turns.
- **FR-003**: The provider MUST NOT report a USD cost on any result.
- **FR-004**: When a turn fails, the provider MUST emit a final result marked as an error that includes a typed failure.
- **FR-005**: The provider MUST classify failures using Copilot's structured error fields only, never the error message text.
- **FR-006**: The provider MUST map authentication errors with the no-account code to the authentication failure class.
- **FR-007**: The provider MUST map quota errors to the quota failure class.
- **FR-008**: The provider MUST map rate-limit errors to the rate-limit failure class and include the retry delay in milliseconds when Copilot supplies a valid one.
- **FR-009**: The provider MUST map errors with the request-too-large code to the request-size/context failure class.
- **FR-010**: The provider MUST report "stream ended without result" when the event stream ends before the turn finishes normally and no more specific error was received.
- **FR-011**: The provider MUST map configuration and startup errors to the misconfigured failure class.
- **FR-012**: The provider MUST map every other error to the unknown failure class.
- **FR-013**: The provider MUST use the exact failure class names defined by the Archon contract at the pinned release; any name in this spec that differs from the contract is superseded by the contract.
- **FR-014**: The provider MUST declare token reporting as supported and MUST NOT declare cost reporting or spend limit.
- **FR-015**: The provider MUST NOT retry failed turns; retries are owned by the Archon engine.
- **FR-016**: Failure details MUST NOT expose credentials or user prompt text.

### Key Entities

- **Turn usage**: The total token counts for one turn (input, output, reasoning, cache read, cache write), accumulated across all model calls in the turn.
- **Typed failure**: A machine-readable classification of why a turn failed, optionally carrying a retry delay for rate limits.
- **Error signal**: Copilot's structured error information (error type and error code) that drives classification.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For turns with multiple model calls, 100% of reported token totals equal the sum of the individual calls' token counts.
- **SC-002**: 0 results ever contain a monetary cost value.
- **SC-003**: Each of the seven failure categories (authentication, quota, rate limit, request too large, stream ended without result, misconfigured, unknown) is produced by at least one recorded error scenario, and 100% of those scenarios classify correctly.
- **SC-004**: Changing only the message text of an error, with structured fields unchanged, never changes its classification.
- **SC-005**: 100% of the Archon failure conformance cases pass on the primary developer platform (Windows).
- **SC-006**: 100% of failed turns end with exactly one error result that carries a failure class.

## Assumptions

- Depends on the session and streaming turn behaviour from spec 03 being available.
- The Archon contract at the pinned release defines the failure class names; "quota exhausted" and similar names here are working names to be verified.
- Copilot's cost is a billing multiplier rather than a currency amount, so no cost is derived or estimated.
- Retries, back-off and spend limiting are out of scope.
- Reported usage excludes any figures Copilot does not provide; absent categories are treated as zero.
