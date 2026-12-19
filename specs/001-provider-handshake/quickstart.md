# Quickstart: validating the handshake

## Prerequisites

- `uv`, Python 3.11+ (3.14 locally), Bun (for the conformance harness).
- Dependencies synced: `uv sync --all-groups`.

## 1. Regenerate contract models (expect no diff)

Run the documented regeneration command (defined in the README during implementation), then `git diff --exit-code src/archon_copilot/contract_models.py`.

## 2. Static checks and unit tests

```powershell
.\.venv\Scripts\python.exe -m ruff check
.\.venv\Scripts\python.exe -m mypy src
.\.venv\Scripts\python.exe -m pytest
```

Expected: all pass, including the descriptor validated by `jsonschema` and framing edge cases (16 MiB boundary, split UTF-8, blank lines).

## 3. Manual smoke over stdio

Send one `initialize` request line to `archon-provider-github-copilot`:
expect a single response line with `agentCapabilities._meta.archon.id == "github-copilot"`; an unknown method returns `-32601`; closing stdin exits within 2 s.

## 4. Conformance harness

```powershell
cd conformance; bun install; bun test
```

Expected: handshake cases pass against the executable.

## 5. Platforms

Repeat steps 2–4 on Windows and Linux (CI matrix). Check that stdout in every run holds only JSON-RPC lines (see [contract](contracts/stdio-jsonrpc.md), [data model](data-model.md)).
