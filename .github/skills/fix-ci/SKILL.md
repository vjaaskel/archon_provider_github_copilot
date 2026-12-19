---
name: "fix-ci"
description: "Diagnose and fix failing GitHub Actions CI for this repo. Use when the user asks to fix CI, a failing workflow, or pastes a CI error. Never commits."
---

# Fix CI

Fix failing CI end to end. **Never run `git commit` or `git push`**; leave
changes in the working tree for the user to commit.

## 1. Discover the failure

- If the user pasted an error, start from it.
- Otherwise fetch the latest failed run for the current branch with the GitHub
  tools (`actions_list`, `actions_get`, `get_job_logs`) or
  `gh run list --branch <branch> --limit 5` then
  `gh run view <id> --log-failed`.
- Read `.github/workflows/*.yml` and identify the exact failing step and the
  command it runs. Note the Python version and OS matrix.

## 2. Classify the cause

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Failed to spawn: ruff` (or `mypy`, `prek`) | Tool is in the `lint` group, but only `uv sync` (default `dev` group) ran | Use `uv sync --all-groups` in the workflow step |
| `Failed to spawn: pytest` | Test tools are in the `dev` group and it was not synced | Use `uv sync --all-groups` |
| `uv.lock` out of date / `--locked` fails | `pyproject.toml` changed without relocking | Run `uv lock` |
| `git diff --exit-code contract_models.py` fails | Generated models stale | Run `uv run python scripts/regen_contract_models.py` |
| ruff, mypy or prek hook failure | Code or style issue | Reproduce locally (step 3) |
| Passes locally, fails in CI | Python version (CI uses 3.11, local `.venv` may differ), OS (Linux vs Windows paths, line endings), missing group | Reproduce with `uv run --python 3.11 ...` |

Dependency groups: `dev` (pytest, codegen) and `lint` (ruff, mypy, prek).
CI steps that run linters or type checks need `--all-groups`.

## 3. Reproduce locally

Use direct venv paths, no activation:

```powershell
uv sync --all-groups
.\.venv\Scripts\ruff.exe check src tests scripts
.\.venv\Scripts\mypy.exe src
.\.venv\Scripts\pytest.exe
.\.venv\Scripts\prek.exe run --all-files
```

Run only the commands that match the failing step first, then the full prek
run.

## 4. Fix

- Fix the root cause in code or workflow, not by weakening checks, adding
  `# type: ignore`, or skipping steps.
- Do not hand-edit `.copier-answers.agent-instructions.yml`, `.agents/skills/`,
  or generated `contract_models.py`.
- Never run `ruff check --fix` without paths; scope to `src tests scripts`.
- New `.py` files need the copyright header from `.mit-copyright.txt`.

## 5. Verify and report

- Re-run the failing command, then
  `.\.venv\Scripts\prek.exe run --all-files` until all hooks pass (re-run after
  auto-fixes).
- Summarize the cause, the files changed, and what was verified. If the failure
  cannot be reproduced locally, say so and explain what was inferred from logs.
- Remind the user that changes are uncommitted.
