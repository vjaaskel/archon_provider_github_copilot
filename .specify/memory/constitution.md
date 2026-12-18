<!--
Sync Impact Report
Version change: (unratified template) → 1.0.0
Modified principles: none (initial adoption; all template placeholders replaced)
Added sections: Core Principles I–VI, Technical Constraints, Development Workflow & Quality Gates,
  Governance
Removed sections: none
Follow-up TODOs:
- TODO(PUBLISHING): publishing under `nlsfi` (MML approval, IP terms) is still an open question in
  the brief.
-->
# archon-copilot Constitution

This project is `archon-provider-github-copilot`: an Archon provider plugin that runs Archon
workflow nodes on GitHub Copilot through the Copilot SDK for Python.

## Core Principles

### I. Contract Fidelity (NON-NEGOTIABLE)
The Archon provider contract is the source of truth for every message, field name and enum value.
- The project MUST pin one Archon release and read the contract schema from that release tag,
  never from `dev`.
- Pydantic models MUST be generated from the pinned schema and committed; they MUST NOT be
  hand-edited and MUST be regenerated on every Archon protocol bump.
- Code MUST NOT guess field names, failure classes or chunk kinds that the schema defines.
Rationale: the protocol has changed several times in a few months, and older protocols fail at
connect.

### II. Honest Capabilities
The provider MUST declare only the capabilities it enforces.
- Start minimal; widen a capability only after conformance tests for it pass.
- Structured output MUST be declared `best-effort` until schema-constrained decoding is verified.
- Session fork, hooks, MCP, skills and spend limits MUST NOT be declared while unimplemented.
- `costUsd` MUST NOT be reported, because Copilot cost is a billing multiplier, not USD.
Rationale: Archon treats capabilities as promises and builds engine behaviour on them.

### III. Protocol Hygiene
Stdout is reserved for newline-delimited JSON-RPC.
- Code MUST NOT call `print()` or write non-RPC data to stdout.
- Logging MUST go to stderr or `_archon/log`, and MUST NOT contain credentials or user prompt
  text.
- All stdout writes MUST go through a single writer.
- Unknown methods MUST return `-32601`, unknown request fields `-32602`, and unknown
  notifications MUST be ignored.
- Failures MUST be mapped from structured SDK fields (`errorType`, `errorCode`), never from
  message text.

### IV. Turn Lifecycle Correctness
- Every open tool call MUST be closed with exactly one terminal update.
- `settled` MUST be emitted only after no observed work remains, and MUST NOT be emitted on
  cancellation.
- Cancellation MUST abort the Copilot turn promptly, and the process MUST exit when stdin closes.
- Long tool runs MUST emit heartbeats so the Archon idle watchdog does not fire.

### V. Secure by Default
Archon runs unattended, so safety is enforced in code.
- Tool permissions MUST use a custom handler; blanket approval is forbidden.
- A pre-tool-use hook MUST deny file tools outside the working directory and tool calls matching
  configured `protectedPaths`, and MUST log each denial.
- Nodes MUST start without ambient skills, plugins or MCP servers unless a node names them.
- The provider MUST NOT place user credentials in environments or refresh them itself; it MUST
  request them from the host.
- The protected-path hook is a tripwire, not a barrier, and documentation MUST NOT present it as
  one.

### VI. Test-First, Verified Against Archon
- New behaviour MUST have a failing test before implementation.
- Event mapping MUST be tested with a fake Copilot session replaying recorded event streams.
- The Archon conformance suite MUST pass both in-process and against the built executable,
  including cancellation with real descendant processes.
- Windows and Linux MUST both be tested before a release.

## Technical Constraints

- Language and tooling: Python with `uv`, `src/` layout, `uv_build` backend, `asyncio`. The
  minimum supported version is Python 3.11; code MUST NOT use features newer than 3.11 and CI
  MUST test on 3.11 (local development may use 3.14). Linting
  and typing use `ruff` and `mypy --strict`; tests use `pytest` and `pytest-asyncio`. Add
  dependencies with `uv add`.
- Official Copilot SDK package and exact versions MUST be pinned and recorded in
  `pyproject.toml`/`uv.lock`.
- Provider id is `github-copilot`; the executable is `archon-provider-github-copilot`.
- Releases ship one executable per platform (`archon-provider-github-copilot-<os>-<arch>`, `.exe`
  on Windows) with a `checksums.txt` in `sha256sum` format, installable via `archon plugin add`.
- First-release scope excludes session fork, inline sub-agents, Archon-managed hooks, MCP and
  skills from nodes, spend limits and container exec.
- Every new `.py` file MUST start with the copyright header from `.mit-copyright.txt` as `#`
  comments.
- Files managed by Copier (`.copier-answers.agent-instructions.yml`, `.agents/skills/`) MUST NOT
  be hand-edited.

## Development Workflow & Quality Gates

- Work proceeds in phases, one pull request per phase, each ending with green tests.
- Changes follow the Spec Kit flow: specify, plan, tasks, implement.
- A pull request MUST NOT merge unless lint, type checks and tests pass.
- A release MUST NOT be published unless the definition of done in the exploration brief holds:
  conformance passes, the smoke workflow (including cancel and resume) passes, and no credentials
  or prompt text appear in logs or diagnostics.
- Python changes follow the `nls-python` skill conventions.

## Governance

This constitution supersedes other project practices. Amendments require a pull request that
updates this file, states the rationale and bumps the version; reviewers MUST approve it. Versioning
follows semantic versioning: MAJOR for removed or redefined principles, MINOR for added or
materially expanded principles or sections, PATCH for clarifications. Every pull request review
MUST verify compliance with these principles, and deviations MUST be justified in the pull request.
The maintainer is Ville Jääskeläinen, who approves amendments until another maintainer is named
here. Runtime guidance lives in `AGENTS.md`-style agent instructions and the README.

**Version**: 1.0.0 | **Ratified**: 2026-12-18 | **Last Amended**: 2026-12-18
