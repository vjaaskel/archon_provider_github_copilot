# Quickstart: validating packaging and release

## Prerequisites

- Copilot CLI installed and signed in; `uv sync --all-groups`; Bun (for conformance).
- Archon `0.19.0` or later installed.

## 1. Unit and integration tests (including diagnose)

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Expected: pass; diagnose tests cover CLI missing, invalid path, not authenticated, zero models,
healthy, path precedence and a secret/prompt scan. See [contracts/diagnose.md](contracts/diagnose.md).

## 2. Build the executable locally

```powershell
.\.venv\Scripts\python.exe scripts\build_executable.py
```

Expected: `dist\archon-provider-github-copilot-<os>-<arch>` exists and, run on a machine without
Python, answers the initialize handshake.

## 3. Checksums

```powershell
.\.venv\Scripts\python.exe scripts\make_checksums.py dist
```

Expected: `dist\checksums.txt` in `sha256sum` format; `sha256sum -c` passes. See
[contracts/release-assets.md](contracts/release-assets.md).

## 4. Conformance in both modes

```powershell
cd conformance; bun run setup; bun install; bun test
```

Run again with the provider command variable pointing at the built executable. Expected: both
runs pass on Windows and Linux.

## 5. Install from a release (manual, Windows and Linux)

```powershell
archon plugin add <repository> --tag <tag>
```

Restart the Archon server, then run Archon's doctor check. Expected: provider listed, checksum
verified, doctor passes. A tampered asset is refused. (Confirm exact CLI flags against Archon docs.)

## 6. Smoke workflow and final acceptance

Run `smoke/smoke-github-copilot.yaml` on Windows and Linux: write, read back, structured output,
cancel, resume all pass; logs contain no credentials or prompt text. Then run the SDLC workflow on
a scratch repository with a protected path: the task completes and the denial is logged.
