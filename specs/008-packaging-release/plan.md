# Implementation Plan: Packaging, release and end-to-end validation

**Branch**: `008-packaging-release` | **Date**: 2026-12-20 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/008-packaging-release/spec.md`

## Summary

Make the provider installable with `archon plugin add`: add a root plugin manifest, a tag-triggered
release workflow that builds one PyInstaller one-file executable per platform and publishes them
with a `checksums.txt` only when all four builds succeed, implement the `_archon/diagnose` request
(CLI present / authenticated / models available, secret-free), add a smoke workflow and CI jobs that
run conformance in-process and against the built executable on Windows and Linux, and document
install, prerequisites and limitations in the README.

## Technical Context

**Language/Version**: Python 3.11 minimum (CI), 3.14 local; no features newer than 3.11

**Primary Dependencies**: `github-copilot-sdk==1.0.35`, `pydantic`, `jsonschema`; new build-only dependency: `pyinstaller`

**Storage**: N/A

**Testing**: `pytest` (unit + integration), Bun conformance suite in `conformance/` pinned to Archon `v0.20.2`, smoke workflow

**Target Platform**: Windows x64, Linux x64, Linux arm64, macOS arm64 (only Windows and Linux x64 validated in automation)

**Project Type**: CLI / stdio JSON-RPC provider plugin

**Performance Goals**: Install-to-first-run under 5 minutes (SC-001); executable starts and answers handshake without Python installed

**Constraints**: stdout reserved for JSON-RPC; diagnostics must not contain credentials or prompt text; unsigned binaries; no partial releases

**Scale/Scope**: 4 release assets + checksums; 1 manifest; 1 diagnose handler; 2 workflow changes

## Constitution Check

| Gate | Status |
| --- | --- |
| I. Contract fidelity: diagnose uses generated `ProviderDiagnoseRequest/Response`, `Check`, `Status4`; no hand edits | Pass |
| II. Honest capabilities: no capability widened; descriptor unchanged | Pass |
| III. Protocol hygiene: diagnose through the single writer; no `print`; no secrets in messages | Pass |
| IV. Turn lifecycle: unchanged; smoke covers cancel and resume | Pass |
| V. Secure by default: no credentials in diagnose env or output | Pass |
| VI. Test-first; conformance in-process and against executable on Windows and Linux | Pass (planned in CI) |
| Technical constraints: asset naming, `sha256sum` format, Python 3.11 CI | Pass |

Post-design re-check: still passes; the only new dependency (PyInstaller) is build-only.

## Project Structure

### Documentation (this feature)

```text
specs/008-packaging-release/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── plugin-manifest.md
│   ├── release-assets.md
│   └── diagnose.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
<manifest>                          # plugin manifest at repo root (filename per Archon v0.20.2)
src/archon_copilot/
├── diagnose.py                     # CLI/auth/models checks (new)
├── credentials.py                  # shared CLI path resolution (edit)
└── dispatch.py                     # route diagnose request (edit)
scripts/
├── build_executable.py             # PyInstaller wrapper, names asset by os/arch (new)
└── make_checksums.py               # sha256sum-format checksums.txt (new)
tests/
├── unit/test_diagnose.py
├── unit/test_make_checksums.py
└── integration/test_diagnose_flow.py
conformance/                        # add run-against-executable mode (env var for command)
smoke/
└── smoke-github-copilot.yaml       # Archon smoke workflow (new)
.github/workflows/
├── ci.yml                          # add build + conformance-against-exe + smoke jobs
└── release.yml                     # tag-triggered matrix build, all-or-nothing publish (new)
README.md                           # install, prerequisites, restart, platforms, limitations
```

**Structure Decision**: Single project. New behaviour lives in one new module (`diagnose.py`) plus
packaging scripts and workflows; no change to turn or session code.

## Complexity Tracking

No constitution violations.
