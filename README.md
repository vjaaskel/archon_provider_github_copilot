# archon-copilot

An [Archon](https://github.com/coleam00/Archon) provider plugin that runs workflow
nodes on GitHub Copilot. This stage implements the stdio JSON-RPC handshake: the
`initialize` request, error handling, `_archon/log` notifications and shutdown on stdin
EOF. Sessions and prompts are not implemented yet.

The executable is `archon-provider-github-copilot` (provider id `github-copilot`).
Supported Python: 3.11+.

## Contract pin

Message shapes come from the Archon contract schema at release tag `v0.20.2`
(protocol 8), stored in `contract/` (see `contract/PIN.md`). Pydantic models are
generated from it and committed; never edit `src/archon_copilot/contract_models.py`.
Regenerate after changing the pin (expect no diff otherwise):

```powershell
uv run python scripts/regen_contract_models.py
git diff --exit-code src/archon_copilot/contract_models.py
```

## Development

```powershell
uv sync --all-groups
uv run ruff check src tests scripts
uv run mypy src
uv run pytest
```

### Conformance harness

Needs [Bun](https://bun.sh). The contract package is not on npm, so `setup` checks out
the pinned tag into `conformance/.archon`:

```powershell
cd conformance
bun run setup
bun install
bun test
```
