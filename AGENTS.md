# Agent Instructions — archon_copilot

## Purpose

Python 3.14 project (`archon-copilot`) using a `src/` layout. Code lives in
`src/archon_copilot/`; the CLI entry point is `archon_copilot:main`
(see `[project.scripts]` in `pyproject.toml`). The project is currently an
early-stage stub.

## Key libraries

- Package manager: `uv` (`pyproject.toml`, `uv.lock`); build backend `uv_build`.
- No runtime dependencies; dev group contains `copier`.
- Virtual environment: `.venv` at repo root (CPython 3.14.2, created by uv).
  Use direct paths such as `.\.venv\Scripts\python.exe`; do not rely on shell
  activation.

## Related repos

- [nlsfi/agent-instructions-template](https://github.com/nlsfi/agent-instructions-template)
  — Copier template that manages the agent instruction files and skills
  (see `.copier-answers.agent-instructions.yml`).

## Common pitfalls

1. Do not hand-edit `.copier-answers.agent-instructions.yml` or the installed
   skills under `.agents/skills/`; they are Copier-managed.
2. No pytest, mypy, ruff or pre-commit configuration exists yet; do not assume
   those tools are installed in `.venv`. Add dependencies with `uv add`.
3. Every new `.py` file must start with the copyright header from
   `.mit-copyright.txt`, written as `#` comment lines (current year), followed
   by a blank line. The `insert-license` pre-commit hook enforces this and
   fails the commit when it has to add the header itself.

## Agent Skills

- When editing Python files, load `nls-python`.
- When writing acceptance criteria for a ticket, load `nls-acceptance-criteria`.
- When verifying an implementation against acceptance criteria, load `nls-verify-criteria`.
- When writing a PR description or change summary, load `nls-change-summary`.
- When asked for a security review, load `nls-security-review`.
- When asked to audit or refresh AI instructions or documentation, load `nls-ai-housekeeping`.

## Reference documentation

When working in an area covered by these files, read them first:

- [README](README.md)
