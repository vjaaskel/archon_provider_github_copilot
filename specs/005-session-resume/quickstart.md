# Quickstart: Session resume

## Prerequisites

```powershell
uv sync --all-groups
```

## Automated validation

```powershell
.\.venv\Scripts\python.exe -m pytest tests -k "resume or not_found or capabilities"
.\.venv\Scripts\prek.exe run --all-files
```

Expected: fake-session tests cover resume, not found (zero model calls), non-missing-session failures,
fork rejection and capabilities; prek passes.

## Manual check (real Copilot, authenticated)

1. Run a turn that states a fact; note `sessionId` from its `result`.
2. Start a new `session/new` with `resumeSessionId` set to that id and prompt for the fact: the answer
   recalls it and the `result` has `resumed: true`.
3. Repeat with `resumeSessionId: "does-not-exist"`: `session/new` succeeds, the prompt yields one
   `result` with `sessionNotFound: true` and no model call; a fresh `session/new` works normally.
4. Inspect `initialize`: `sessionResume: true`, no `sessionFork`.

Details: [contract](contracts/session-resume.md), [data model](data-model.md).
