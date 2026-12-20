# Quickstart: validating usage and failures

## Prerequisites

```powershell
uv sync --all-groups
```

## Validate

1. Unit and replay tests:

   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/unit/test_failures.py tests/unit/test_usage.py tests/unit/test_turn.py tests/integration/test_errors.py tests/integration/test_prompt_turn.py
   ```

   Expected: a turn with several `assistant.usage` events yields summed `tokens` and no `cost`;
   each recorded error maps to the class in [research.md](research.md) D3; changing only the
   message text never changes the class.

2. Capabilities: `costReporting` and `costControl` remain `false`
   (`tests/unit/test_descriptor.py`).

3. Full gate before finishing:

   ```powershell
   .\.venv\Scripts\prek.exe run --all-files
   ```

   Expected: all hooks pass.

Shapes are defined in [contracts/usage-failures.md](contracts/usage-failures.md) and
[data-model.md](data-model.md).
