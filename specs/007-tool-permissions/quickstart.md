# Quickstart: validating tool permissions

Run from the repo root on Windows; use direct venv paths (no activation).

## Prerequisites

```powershell
uv sync --all-groups
```

## 1. Automated checks

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_protected.py tests\unit\test_permissions.py tests\unit\test_logging.py tests\integration\test_tool_permissions.py
.\.venv\Scripts\prek.exe run --all-files
```

Expected: all pass. Covered cases are listed in [contracts/tool-permissions.md](contracts/tool-permissions.md) and the
entities in [data-model.md](data-model.md).

## 2. Directory boundary (User Story 1)

Request a read of a file inside the cwd and of `..\outside.txt` through the fake session. Expected: first approved,
second rejected; also rejected: other-drive path, UNC path, mixed separators and upper-case variants that resolve
outside, and a symlink (junction/symlink) pointing outside.

## 3. Protected paths (User Story 2)

Configure `protectedPaths: ["inventories/**/hosts*"]`. Expected: reading `inventories\prod\hosts.yml` is denied; a
shell command mentioning `inventories/prod/hosts` is denied; `README.md` is allowed; with no patterns only the
directory rule applies; an invalid pattern fails session creation.

## 4. Audit log (User Story 3)

Trigger one denial of each reason. Expected on stderr/`_archon/log` only: one `tool_denied` entry per denial with
tool, reason and pattern where relevant; no paths, contents, credentials or prompt text; stdout carries only
JSON-RPC.

## 5. Clean start (User Story 4)

Unit test asserts the recorded session options contain the ambient-config-off flags. Manual check with a real CLI:
in a repo with `.github/copilot-instructions.md`, a skill and `.mcp.json`, ask the model to list its tools; expected:
none of them appear.
