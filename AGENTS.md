# Agent Instructions — archon_copilot

## Purpose

Python 3.14 project (`archon-copilot`) using a `src/` layout. Code lives in
`src/archon_copilot/`; the CLI entry point is `archon_copilot:main`
(see `[project.scripts]` in `pyproject.toml`). The project is currently an
early-stage stub.

## Key libraries

- Package manager: `uv` (`pyproject.toml`, `uv.lock`); build backend `uv_build`.
- Runtime dependencies: `pydantic`, `github-copilot-sdk` (pinned).
- Virtual environment: `.venv` at repo root (created by uv).
  Use direct paths such as `.\.venv\Scripts\python.exe`; do not rely on shell
  activation.

## Related repos

- [nlsfi/agent-instructions-template](https://github.com/nlsfi/agent-instructions-template)
  — Copier template that manages the agent instruction files and skills
  (see `.copier-answers.agent-instructions.yml`).

## Common pitfalls

1. Do not hand-edit `.copier-answers.agent-instructions.yml` or the installed
   skills under `.agents/skills/`; they are Copier-managed.
2. Tooling lives in the `lint` and `dev` groups (`uv sync --all-groups`):
   ruff, mypy, prek, pytest. Add dependencies with `uv add`.
3. Every new `.py` file must start with the copyright header from
   `.mit-copyright.txt`, written as `#` comment lines (current year), followed
   by a blank line. The `insert-license` pre-commit hook enforces this and
   fails the commit when it has to add the header itself.
4. Before finishing, run `.\.venv\Scripts\prek.exe run --all-files` and fix
   every failure; the run must end with all hooks passing (re-run after any
   hook auto-fixes files). Do not report work as done while prek fails.
   `ruff check` and `pytest` alone are not enough. Never run
   `ruff check --fix` without paths: scope it to `src tests scripts` so it
   cannot rewrite Copier-managed `.agents/`.
5. Prek-specific rules that plain ruff/pytest runs miss:
   - markdownlint (MD060): table separator rows use `| --- | --- |`.
   - yamllint (strict): flow lists need inner spaces, `[ a, b ]`.
   - mypy runs in an isolated env covering `src` and `tests`; third-party
     packages it needs go in `additional_dependencies` of the mypy hook in
     `.pre-commit-config.yaml`. Avoid `# type: ignore` (it breaks as
     `unused-ignore` when types resolve differently); use `Any` annotations or
     Protocols instead.
   - Generated `contract_models.py` is excluded from ruff and mypy; never
     hand-edit it.

6. The smoke test (`.\.venv\Scripts\python.exe scripts\run_smoke.py`, workflow in
   `smoke/smoke-github-copilot.yaml`) runs real Copilot turns through Archon and consumes
   tokens. It needs the Archon CLI (`ARCHON_CLI` overrides `archon`) and a Copilot login,
   and is not part of CI. Run it after important or large changes (provider
   behaviour, turn lifecycle, packaging); do not run it after minor changes.

## Agent Skills

- When editing Python files, load `nls-python`.
- When writing acceptance criteria for a ticket, load `nls-acceptance-criteria`.
- When verifying an implementation against acceptance criteria, load `nls-verify-criteria`.
- When writing a PR description or change summary, load `nls-change-summary`.
- When asked to fix CI or a failing workflow, load `fix-ci` (never commit).
- When asked for a security review, load `nls-security-review`.
- When asked to audit or refresh AI instructions or documentation, load `nls-ai-housekeeping`.

## Reference documentation

When working in an area covered by these files, read them first:

- [README](README.md)
