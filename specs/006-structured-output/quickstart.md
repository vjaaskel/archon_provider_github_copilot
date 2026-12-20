# Quickstart: Validating structured output

Prerequisites: `uv sync --all-groups`; run from the repo root on Windows PowerShell.

## 1. Unit and integration tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_structured.py tests\unit\test_turn.py tests\integration\test_structured_output.py
```

Expected: pass. Covered scenarios (see [contract](contracts/structured-output.md)):

- conforming response gives `structuredOutput` and the usual text, session id and usage;
- non-JSON, fenced, empty, wrong-type and missing-field responses give `schema_unmet` with no `structuredOutput`;
- invalid schema gives `schema_unmet` and the fake session records no `send`;
- no `outputFormat` gives a result identical to before;
- other failures and cancellation skip validation;
- the fake session records `response_schema` equal to the supplied schema; resumed sessions behave the same.

## 2. Capabilities

```powershell
.\.venv\Scripts\python.exe -m pytest tests\unit\test_descriptor.py
```

Expected: `structuredOutput == "best-effort"`, no `structuredOutputCorrection`.

## 3. Conformance and gates

Run the Archon structured-output conformance cases against the provider (in-process and built executable), then:

```powershell
.\.venv\Scripts\prek.exe run --all-files
```

Expected: all hooks pass; stdout stays JSON-RPC only.
