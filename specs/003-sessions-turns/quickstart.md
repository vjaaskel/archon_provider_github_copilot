# Quickstart: Validating Sessions, Turns and Cancellation

## Prerequisites

```powershell
uv sync --all-groups
```

## In-process validation (fake Copilot session)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit tests/integration -k "events or turn or cancel or session"
```

Expected: recorded-stream replays pass — one `result` then one `settled` for a normal turn
(US1); one closing update per tool call for normal, missing, duplicate and abnormal ends (US2);
heartbeats for long shell output (US3); on cancel, tool calls closed as `cancelled` and no
`settled` (US4).

## Descendant-process cancel (real processes)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/integration/test_cancel_processes.py
```

Expected: a spawned child process is gone and streaming stops within 2 s of cancel.

## Built executable

Run the Archon conformance suite against the built executable on Windows and Linux (turn and
cancel cases), per `README.md`.

## Gate

```powershell
.\.venv\Scripts\prek.exe run --all-files
```

Expected: all hooks pass. Contract details: [contracts/sessions-turns.md](contracts/sessions-turns.md);
state: [data-model.md](data-model.md).
