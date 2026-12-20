# Feature Specification: Structured output

**Feature Branch**: `006-structured-output`

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "spec 06 — Let Archon workflow nodes request structured output from Copilot. When a node supplies an output format (a JSON Schema), the provider asks Copilot for a response matching it, validates the response locally, and returns the parsed object in the result. If the response does not match, the provider returns a typed failure so the Archon engine can retry. The capability is declared best-effort until enforcement is proven."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Get a schema-conforming object from a node (Priority: P1)

A workflow author adds an output format (a JSON Schema) to a node that runs on the Copilot provider. They want the node's result to contain a parsed object that conforms to that schema, so downstream nodes can consume it without parsing free text.

**Why this priority**: This is the core value of the feature; without it nodes cannot rely on machine-readable Copilot output.

**Independent Test**: Run a turn with a simple object schema against a response that conforms and verify the result carries the parsed object under the structured-output field.

**Acceptance Scenarios**:

1. **Given** a turn request with an output format, **When** the provider sends the prompt to Copilot, **Then** the schema is passed to Copilot as the required response shape.
2. **Given** Copilot returns a response that conforms to the schema, **When** the turn completes, **Then** the result is a success carrying the parsed object in the structured-output field.
3. **Given** a turn request without an output format, **When** the turn completes, **Then** the result contains no structured-output field and behaves exactly as before this feature.
4. **Given** a conforming response, **When** the result is produced, **Then** the usual result content (text, session identifier, usage) is still present.

---

### User Story 2 - Receive a typed failure when the response does not conform (Priority: P1)

When Copilot's response is not valid JSON or does not match the schema, the Archon engine needs a clear, machine-readable failure so it can decide whether to retry. The provider must never report such a turn as a success.

**Why this priority**: Returning unvalidated data as success would silently break downstream nodes; equal in importance to the success path.

**Independent Test**: Feed a non-conforming response (wrong type, missing required field, non-JSON text) and verify each yields an error result with a typed failure and no structured-output field.

**Acceptance Scenarios**:

1. **Given** a response that is not valid JSON, **When** the turn completes, **Then** the result is an error with a typed failure and no structured-output field.
2. **Given** a response that is valid JSON but violates the schema (wrong type or missing required field), **When** the turn completes, **Then** the result is an error with a typed failure and no structured-output field.
3. **Given** a non-conforming response, **When** the failure is reported, **Then** the usage accumulated during the turn is still included.
4. **Given** a non-conforming response, **When** the failure is reported, **Then** the provider does not retry; the engine decides whether to retry.
5. **Given** a non-conforming response, **When** the failure details are inspected, **Then** they identify what kind of mismatch occurred without exposing user prompt text or credentials.

---

### User Story 3 - Honest capability declaration (Priority: P2)

Archon decides how to treat the provider based on declared capabilities. The provider declares structured output as best-effort, because Copilot's structured output is experimental and enforcement is unproven, and declares structured-output correction only as far as it is actually implemented.

**Why this priority**: Prevents Archon from assuming guarantees the provider cannot give, but depends on stories 1 and 2.

**Independent Test**: Read the declared capabilities and run the structured-output conformance cases.

**Acceptance Scenarios**:

1. **Given** the provider is queried for capabilities, **When** the response is read, **Then** structured output is declared best-effort, not enforced.
2. **Given** the provider is queried for capabilities, **When** the response is read, **Then** structured-output correction is declared as none, since the provider performs no correction of its own.
3. **Given** the Archon structured-output conformance cases, **When** they are run against the provider, **Then** they all pass on Windows.

---

### Edge Cases

- The schema supplied is itself invalid or unsupported: the turn fails with a typed failure rather than sending a malformed request or crashing.
- Copilot returns the conforming object wrapped in extra text or a code fence: treated as non-conforming unless the response is exactly a valid JSON value.
- Copilot returns an empty response: non-conforming, typed failure.
- The turn fails for another reason (authentication, quota, cancellation): that failure takes precedence and no structured-output validation is attempted.
- The turn is a resumed session: structured output behaves identically.
- The response is very large: validation completes without hanging the turn.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: When a turn request includes an output format, the provider MUST pass its JSON Schema to Copilot as the required response shape.
- **FR-002**: When Copilot's response is valid JSON that conforms to the schema, the provider MUST return the parsed object in the result's structured-output field, using the field name defined by the Archon contract at the pinned release.
- **FR-003**: The provider MUST validate every response locally against the supplied schema before reporting success, regardless of whether Copilot claims to enforce the schema.
- **FR-004**: When the response is not valid JSON or does not conform to the schema, the provider MUST emit a final error result with a typed failure and MUST NOT include a structured-output field.
- **FR-005**: The typed failure for a non-conforming response MUST use a failure class defined by the Archon contract at the pinned release; any class name in this spec that differs from the contract is superseded by the contract.
- **FR-006**: The provider MUST include usage accumulated during the turn in the result for both conforming and non-conforming responses.
- **FR-007**: The provider MUST NOT retry or re-prompt after a non-conforming response; retries are owned by the Archon engine.
- **FR-008**: When no output format is supplied, the provider MUST NOT request structured output or alter the result.
- **FR-009**: When the supplied schema is invalid or unsupported, the provider MUST fail the turn with a typed failure instead of sending the request.
- **FR-010**: When the turn fails for any other reason, that failure MUST be reported unchanged and no structured-output validation attempted.
- **FR-011**: The provider MUST declare structured output as best-effort and MUST NOT declare it as enforced unless enforcement is verified for the allowed models.
- **FR-012**: The provider MUST declare structured-output correction as none.
- **FR-013**: Failure details for non-conforming responses MUST NOT include credentials or user prompt text, and the provider MUST NOT write them to standard output or logs.

### Key Entities

- **Output format**: The JSON Schema supplied by a node describing the required shape of the response.
- **Structured result**: The parsed object returned in the turn result when the response conforms.
- **Schema mismatch failure**: The typed failure returned when the response is not valid JSON or violates the schema.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of turns with an output format and a conforming response return a parsed object that matches the schema.
- **SC-002**: 0% of non-conforming responses (wrong type, missing field, non-JSON, empty) are reported as success across the test cases.
- **SC-003**: Every non-conforming case yields a typed failure that the engine can act on without inspecting message text.
- **SC-004**: Turns without an output format produce results identical to those before this feature.
- **SC-005**: All Archon structured-output conformance cases pass on Windows.
- **SC-006**: The declared capabilities match actual behaviour: no capability above best-effort is claimed.

## Assumptions

- Depends on specs 03 (sessions and turns) and 04 (usage and typed failures); the failure result path and usage totals from those specs are reused.
- The output format is a JSON Schema as defined by the Archon contract at the pinned release; the structured-output field name is read from that contract.
- Copilot's structured output is experimental; enforcement by schema-constrained decoding is not assumed, which is why local validation is mandatory.
- Moving the capability to enforced is a later decision, requiring documented enforcement for the allowed models plus passing conformance cases; it is out of scope here.
- Retry and correction logic is owned by the Archon engine and out of scope.
- Windows is the primary developer platform; all tests must pass there.
