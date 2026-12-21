# Feature Specification: Packaging, release and end-to-end validation

**Feature Branch**: `008-packaging-release`

**Created**: 2026-12-20

**Status**: Draft

**Input**: User description: "spec 08 — Make the `github-copilot` provider installable with `archon plugin add` on Windows, Linux and macOS. Each release publishes one self-contained executable per platform plus a checksums file, and the repository carries the plugin manifest Archon reads. The provider reports through `diagnose` whether the Copilot CLI is present, whether the user is authenticated and whether models are available. A smoke workflow proves the full first release end to end on Windows and Linux."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Install the provider from a release (Priority: P1)

A workflow author installs the provider with a single Archon command pointing at the repository and a release tag. Archon reads the plugin manifest, downloads the executable that matches the author's operating system and architecture, verifies it against the published checksums, and registers the provider.

**Why this priority**: Without installation, no other capability is reachable by users. It is the entry point of the first release.

**Independent Test**: On a clean Windows machine and a clean Linux machine, run the plugin install command for a published release tag and confirm the provider is registered and usable.

**Acceptance Scenarios**:

1. **Given** a published release, **When** an author installs it on Windows or Linux, **Then** the provider is installed, its checksum verifies, and it appears as available in Archon.
2. **Given** a published release, **When** an author installs it on macOS (Apple silicon) or Linux arm64, **Then** the matching executable is available as a release asset and installs the same way.
3. **Given** an executable whose checksum does not match the published checksums file, **When** it is installed, **Then** installation is refused.
4. **Given** a running Archon server, **When** the provider is installed or updated, **Then** the documentation tells the author to restart the server for the change to take effect.
5. **Given** an Archon version older than the minimum the manifest declares, **When** the author installs the provider, **Then** installation is rejected as incompatible.

---

### User Story 2 - Maintainer publishes a release (Priority: P1)

A maintainer tags a release and the automation builds one self-contained executable for each supported platform (Windows x64, Linux x64, Linux arm64, macOS arm64), names each asset by operating system and architecture, and publishes them together with a checksums file.

**Why this priority**: Installation depends on release assets being complete, consistently named and verifiable.

**Independent Test**: Tag a release and verify that the release contains exactly the four executables and one checksums file, and that every listed checksum matches its asset.

**Acceptance Scenarios**:

1. **Given** a release tag, **When** the release automation finishes, **Then** the release contains `archon-provider-github-copilot-<os>-<arch>` assets (with `.exe` on Windows) for all four platforms and a `checksums.txt`.
2. **Given** the published `checksums.txt`, **When** a standard SHA-256 checksum verification is run over the downloaded assets, **Then** every entry verifies.
3. **Given** any one platform build fails, **When** the release automation runs, **Then** no partial release is published.
4. **Given** a published executable, **When** it is run on a machine with no Python installation, **Then** it starts and answers the provider handshake.

---

### User Story 3 - Diagnose the Copilot setup (Priority: P1)

An author whose provider does not work runs Archon's health check. The provider reports whether the Copilot command-line tool is installed, whether the user is signed in, and whether models are available, with enough detail to know what to fix and without exposing any secrets.

**Why this priority**: The first release requires a pre-installed Copilot CLI and a signed-in user; clear diagnostics are the only way to self-serve when either is missing.

**Independent Test**: Run the health check with the CLI missing, with the CLI present but not signed in, and with everything working; verify each state is reported distinctly.

**Acceptance Scenarios**:

1. **Given** no Copilot CLI is installed or configured, **When** the health check runs, **Then** it reports the CLI as missing and says how to install it or point the provider at it.
2. **Given** a CLI path set in the provider configuration or in the `COPILOT_CLI_PATH` environment variable, **When** the provider needs the CLI, **Then** it uses that path; the configured path takes precedence over the environment variable.
3. **Given** the CLI is present but the user is not authenticated, **When** the health check runs, **Then** it reports an authentication problem separately from the missing CLI.
4. **Given** the CLI is present and the user is authenticated, **When** the health check runs, **Then** it reports whether models are available and how many.
5. **Given** any diagnostic outcome, **When** its output is inspected, **Then** it contains no tokens, credentials or user prompt text.
6. **Given** a fully working setup, **When** Archon's doctor check runs, **Then** it passes with the provider installed.

---

### User Story 4 - Prove the release end to end (Priority: P2)

A maintainer runs automated validation before releasing: the provider conformance suite runs both in-process and against the built executable, and a smoke workflow using the `github-copilot` provider exercises a real turn, on Windows and Linux.

**Why this priority**: It gates the release but does not deliver user-facing function by itself.

**Independent Test**: Run the validation pipeline on Windows and Linux and confirm all conformance cases and smoke steps pass.

**Acceptance Scenarios**:

1. **Given** the built executable, **When** the conformance suite runs in-process and against the executable, **Then** both runs pass, including cancellation with real descendant processes.
2. **Given** the smoke workflow, **When** it runs, **Then** it writes a file, reads it back with a bash node, produces output that satisfies a structured-output schema, cancels a turn mid-way, and resumes a session.
3. **Given** the validation pipeline, **When** it runs on Windows and on Linux, **Then** it passes on both.
4. **Given** the pipeline's logs, stderr and diagnostics, **When** scanned, **Then** they contain no credentials or user prompt text.

---

### User Story 5 - Complete a real task (Priority: P3)

Before declaring the first release done, a maintainer runs the `archon-ship` workflow (or the chosen SDLC workflow) on Copilot against a scratch repository and confirms it completes one real task. During this, a configured protected path is denied and the denial is logged.

**Why this priority**: It is the final acceptance evidence for the release, run manually once rather than on every build.

**Independent Test**: Run the workflow on a scratch repository with a protected path configured and verify the task completes and the denial is recorded.

**Acceptance Scenarios**:

1. **Given** a scratch repository and the installed provider, **When** the SDLC workflow runs, **Then** it completes one real task.
2. **Given** a configured protected path that the model tries to read, **When** the workflow runs, **Then** the read is denied and the denial is logged.

---

### Edge Cases

- The release tag exists but one platform's asset is missing or misnamed: installation must fail clearly, not install a wrong binary.
- The author's platform has no published asset (for example macOS on Intel): installation reports that the platform is unsupported.
- The Copilot CLI is installed but not on the search path and no path is configured: reported as missing, with guidance.
- The configured CLI path points at a file that does not exist or is not the Copilot CLI: reported as a distinct, actionable problem.
- Models are available for the account but the list is empty: the health check reports no models rather than success.
- The executable is run with output attached to a terminal rather than Archon: it does not write non-protocol text to the protocol stream.
- An antivirus or operating-system policy blocks the unsigned executable: documented as a known limitation in the install guide.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The repository MUST carry a plugin manifest at its root that identifies the plugin as a provider named `github-copilot`, names its executable, and declares the minimum compatible Archon version (0.19.0 or later).
- **FR-002**: Each release MUST publish self-contained executables for Windows x64, Linux x64, Linux arm64 and macOS arm64, requiring no separate language runtime on the host.
- **FR-003**: Release assets MUST be named `archon-provider-github-copilot-<os>-<arch>`, with a `.exe` suffix on Windows.
- **FR-004**: Each release MUST publish a `checksums.txt` listing a SHA-256 checksum for every executable in the standard format accepted by common checksum tools.
- **FR-005**: A release MUST NOT be published unless all four platform builds succeed.
- **FR-006**: The provider MUST be installable on Windows and Linux with the Archon plugin install command using the repository and a release tag.
- **FR-007**: The provider MUST require a pre-installed Copilot CLI on the host, and MUST accept a CLI location through its configuration or the `COPILOT_CLI_PATH` environment variable, with configuration taking precedence.
- **FR-008**: The provider's diagnostics MUST report separately: CLI presence, authentication status, and model availability.
- **FR-009**: Diagnostics MUST give an actionable message for each failure state (CLI missing, invalid CLI path, not authenticated, no models).
- **FR-010**: Diagnostics, logs and stderr MUST NOT contain credentials or user prompt text.
- **FR-011**: Archon's doctor check MUST pass when the provider is installed and the Copilot setup is healthy.
- **FR-012**: The conformance suite MUST run both in-process and against the built executable, on Windows and Linux, as part of automated validation.
- **FR-013**: A smoke workflow using the `github-copilot` provider MUST cover: writing a file, reading it back with a bash node, structured output, cancelling mid-turn, and resuming a session; it MUST run on Windows and Linux.
- **FR-014**: Capabilities declared by the first release MUST be limited to those whose conformance cases pass.
- **FR-015**: The repository documentation MUST describe installation, prerequisites (Copilot CLI and sign-in), the restart-after-install/update requirement, and the supported platform list.
- **FR-016**: The first release MUST NOT be declared done until the SDLC workflow has completed one real task on a scratch repository and the protected-path denial and its logging have been observed.

### Key Entities

- **Plugin manifest**: Repository-root file that tells Archon what the plugin is, its kind, its executable and which Archon versions it works with.
- **Release**: A tagged set of per-platform executables plus one checksums file.
- **Release asset**: One platform-specific executable identified by operating system and architecture.
- **Diagnostic report**: The provider's health result covering CLI presence, authentication and model availability, free of secrets.
- **Smoke workflow**: An Archon workflow on the Copilot provider used as end-to-end proof of the first release.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An author on Windows or Linux with a signed-in Copilot CLI can go from the install command to a first successful provider run in under 5 minutes.
- **SC-002**: 100% of published assets verify against `checksums.txt`, and every release contains all four platform executables.
- **SC-003**: The health check distinguishes CLI missing, not authenticated, and no models available in 100% of the tested states, each with a message telling the author what to do next.
- **SC-004**: The conformance suite and smoke workflow pass with zero failures on both Windows and Linux for the release candidate.
- **SC-005**: A scan of all validation logs, stderr and diagnostics finds zero credentials and zero user prompt text.
- **SC-006**: The first-release definition-of-done checklist is 100% satisfied before the release is announced.

## Assumptions

- Archon 0.19.0 or later is the pinned compatibility baseline, and the plugin install command, doctor check and conformance suite behave as documented at that release tag.
- Authors have the Copilot CLI installed and are signed in; bundling or auto-downloading the Copilot runtime is out of scope for the first release.
- Executables are not code-signed or notarized in the first release; this is documented as a limitation.
- macOS arm64 and Linux arm64 are published but only Windows and Linux x64 are validated end to end in automation.
- Specs 01–07 are complete, so the provider handshake, credentials, sessions, usage, resume, structured output and tool permissions already work.
- Publishing under the `nlsfi` organisation requires confirmation with the National Land Survey of Finland and a check of the supplier contract on intellectual property; until then the repository stays where it is.
- The long-term maintainer for protocol version bumps is not yet named; this does not block the first release.
