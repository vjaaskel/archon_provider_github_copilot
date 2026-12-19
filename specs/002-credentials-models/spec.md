# Feature Specification: Credentials and Model Listing

**Feature Branch**: `002-credentials-models`

**Created**: 2026-12-19

**Status**: Draft

**Input**: User description: "Let Archon tell whether the `github-copilot` provider is ready to use and which models it offers. The provider declares a static credential spec listing the environment variables the Copilot SDK reads for a token, answers `_archon/check_credential` with a status that distinguishes 'not connected', 'authenticated but unusable' (no Copilot seat, model blocked by policy) and 'check failed' (transient error), and answers `_archon/list_models` with the models available to the signed-in user. It supports both a logged-in Copilot CLI and a token. It never stores, refreshes or logs user credentials itself; when it needs them it asks the host via `_archon/current_credential`." (Source: `.github/exploration/archon-provider-copilot-spec-02-credentials-models.md`)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Archon learns whether the provider is ready (Priority: P1)

An Archon operator wants to know whether the `github-copilot` provider can run nodes. Archon asks the provider to check its credential and receives a status that says whether the operator is connected, connected but unable to use Copilot, or whether the check itself could not be completed.

**Why this priority**: Readiness is the gate for every later capability. A wrong status (for example, reporting "not connected" during a network blip) sends the operator down the wrong remediation path.

**Independent Test**: Drive the credential check against a fake Copilot client configured for each situation and assert the returned status for each.

**Acceptance Scenarios**:

1. **Given** no Copilot CLI login and no token, **When** Archon checks the credential, **Then** the status is "not connected".
2. **Given** a valid login or token with a Copilot seat and permitted models, **When** Archon checks the credential, **Then** the status is "ready".
3. **Given** an authenticated user without a Copilot seat, **When** Archon checks the credential, **Then** the status is "unusable".
4. **Given** an authenticated user whose model is blocked by policy, **When** Archon checks the credential, **Then** the status is "unusable".
5. **Given** a network or other transient error during the check, **When** Archon checks the credential, **Then** the status is "check failed" and never "not connected".

---

### User Story 2 - Archon lists available models (Priority: P1)

Archon asks the provider which models the signed-in user may use, so the operator can choose a model for a workflow node.

**Why this priority**: Model choice is required to configure any node; without a list the operator must guess identifiers.

**Independent Test**: Request the model list against a fake Copilot client in each state and assert the result kind and contents.

**Acceptance Scenarios**:

1. **Given** a valid login or token, **When** Archon requests models, **Then** the provider returns the models reported by the Copilot SDK.
2. **Given** no login and no token, **When** Archon requests models, **Then** the result is "not connected".
3. **Given** a transient error while listing, **When** Archon requests models, **Then** the result is "failed" and never "not connected".
4. **Given** the Copilot runtime cannot list models, **When** Archon requests models, **Then** the result is "unsupported".

---

### User Story 3 - Provider can be ready from the install environment alone (Priority: P2)

An operator installs the plugin on a host where a Copilot token is already present in the environment. The provider's descriptor lists the environment variables the Copilot SDK reads for a token, so Archon can mark the credential spec as ready without prompting.

**Why this priority**: Unattended hosts (CI, servers) cannot do interactive login; they depend on token-from-environment readiness.

**Independent Test**: Validate the descriptor's credential spec against the pinned Archon contract schema and verify the listed environment variables match those the SDK reads.

**Acceptance Scenarios**:

1. **Given** the descriptor, **When** it is inspected, **Then** it declares a static credential spec whose environment variable list is non-empty.
2. **Given** a token present in one of the listed environment variables, **When** Archon evaluates the spec, **Then** it is considered ready without further input.

---

### User Story 4 - Credentials are never handled unsafely (Priority: P1)

A security-conscious operator needs assurance that the provider never stores, refreshes or leaks user credentials. When it needs a host-held credential, it asks the host.

**Why this priority**: Credential leakage is a release-blocking defect under the project's definition of done.

**Independent Test**: Run all credential and model flows while capturing the process environment, logs and stderr, and assert no credential value appears.

**Acceptance Scenarios**:

1. **Given** a host-held credential is supplied, **When** the provider needs it, **Then** it obtains it by requesting it from the host at that moment.
2. **Given** any credential or model flow, **When** the process environment, logs and stderr are inspected, **Then** no user credential value appears in any of them.
3. **Given** an expired or rejected host-held credential, **When** the provider is affected, **Then** it reports the failure status rather than refreshing the credential itself.

---

### User Story 5 - Operator points the provider at a specific Copilot CLI (Priority: P3)

An operator whose Copilot CLI is not on the default path sets the `cliPath` configuration option, and the provider uses that CLI for credential checks and model listing.

**Why this priority**: Helpful on non-standard installs, but the default path covers most hosts.

**Independent Test**: Configure `cliPath` and verify the client is created with that path.

**Acceptance Scenarios**:

1. **Given** `cliPath` is configured, **When** the provider creates its Copilot client, **Then** it uses the configured path.
2. **Given** `cliPath` points to a missing or unusable CLI, **When** Archon checks the credential, **Then** the result is a failure status that is not "not connected".

---

### Edge Cases

- Both a CLI login and a token exist: the provider uses one deterministically and reports a single status.
- The token is present but invalid or revoked: the status is "not connected" or "unusable" according to the structured signal from the SDK, never "ready".
- Seat missing versus model blocked by policy: both are "unusable", distinguished using structured SDK fields, never message text.
- The Copilot SDK returns an unrecognised error shape: the provider reports "check failed" or "failed" rather than guessing "not connected".
- The model list is empty for an authenticated user: the provider returns an empty list rather than an error.
- The check is requested repeatedly or concurrently: each answer reflects current state and does not corrupt protocol output.
- The Copilot CLI is missing or crashes during a check: reported as a failure status, with no stray output on stdout.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The provider descriptor MUST declare a static credential specification instead of a placeholder.
- **FR-002**: The credential specification MUST list the environment variables the Copilot SDK reads for a token, so a spec can be ready from the install environment alone.
- **FR-003**: The provider MUST support both a logged-in Copilot CLI and a token as sources of authentication.
- **FR-004**: The provider MUST answer `_archon/check_credential` with a status chosen from the values defined in the pinned Archon contract schema.
- **FR-005**: The check MUST report "not connected" only when there is no login and no token.
- **FR-006**: The check MUST report "unusable" when the user is authenticated but has no Copilot seat or the model is blocked by policy.
- **FR-007**: The check MUST report "check failed" for network or other transient errors, and MUST NOT report "not connected" for them.
- **FR-008**: The provider MUST answer `_archon/list_models` with the models available to the signed-in user, as reported by the Copilot SDK.
- **FR-009**: When listing models, the provider MUST return "not connected" if no login or token exists, "unsupported" if the runtime cannot list models, and "failed" for transient errors.
- **FR-010**: Failure classification (seat missing, policy block, transient, not connected) MUST be derived from structured SDK fields, not from message text.
- **FR-011**: The provider MUST NOT store, refresh or persist user credentials.
- **FR-012**: When the provider needs a host-held credential, it MUST request it from the host via `_archon/current_credential`.
- **FR-013**: User credentials MUST NOT appear in any process environment, log entry or stderr output produced by the provider.
- **FR-014**: The provider MUST honour the `cliPath` configuration option when creating the Copilot client.
- **FR-015**: Credential and model responses MUST validate against the pinned Archon contract schema and pass the Archon credential conformance cases.
- **FR-016**: Running sessions and the `diagnose` output are out of scope for this feature.

### Key Entities

- **Credential specification**: Declaration of how the provider authenticates, including the environment variables that may carry a token.
- **Credential status**: The outcome of a readiness check, one of the values defined by the Archon contract (for example ready, not connected, unusable, check failed).
- **Model**: An entry describing a Copilot model available to the signed-in user, including its identifier and display details.
- **Model list result**: Either a list of models or a reason one cannot be given (not connected, unsupported, failed).
- **Host-held credential**: A user credential owned by Archon, obtained on demand and never kept by the provider.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100% of the tested scenarios (no login, ready, no seat, policy block, transient error) the reported status matches the expected status, and no transient error is ever reported as "not connected".
- **SC-002**: With a valid login or token, the model list returned equals the list the Copilot runtime reports for that user.
- **SC-003**: An operator with a token already in the install environment sees the provider as ready without any additional setup step.
- **SC-004**: Across all credential and model flows, 0 occurrences of a user credential value appear in the process environment, logs or stderr.
- **SC-005**: All Archon credential conformance cases pass against the provider, and every status branch is covered by an automated test.
- **SC-006**: A readiness check or model listing completes and returns a response within a time that does not trigger an Archon timeout, including when the Copilot service is unreachable.

## Assumptions

- Depends on spec 001: the handshake, descriptor and wire protocol already work.
- Archon's pinned contract schema defines the status and model-list result values; the exact enum is verified against the pinned release rather than assumed.
- The first release requires a Copilot CLI installed on the host; `cliPath` is the only mechanism to locate a non-default one.
- The names of the environment variables the SDK reads for a token are discovered from the pinned SDK during planning.
- How the SDK signals "no Copilot seat" versus "model blocked by policy" is resolved during planning using structured fields; both map to "unusable" regardless.
- Mapping tests use a fake SDK client rather than live Copilot accounts.
