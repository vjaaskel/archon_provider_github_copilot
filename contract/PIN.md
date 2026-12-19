# Archon contract pin

| Field | Value |
| --- | --- |
| Archon release tag | `v0.20.2` |
| `PROVIDER_PLUGIN_PROTOCOL` | `8` (README of `@archon/provider-contract` 0.20.2; the schema has `"const": 8` on `ProviderPluginDescriptor.protocol` and the initialize request's `_meta.archon.protocol`) |
| ACP protocol version | `1` |
| Max message size | 16 MiB per line, excluding the newline (`PROVIDER_PLUGIN_MAX_MESSAGE_BYTES`) |
| Source URL | <https://raw.githubusercontent.com/coleam00/Archon/v0.20.2/packages/provider-contract/schema/provider-contract.schema.json> |

Never fetch the schema from `dev`. On a protocol bump, replace the schema file, update
this pin and run `uv run python scripts/regen_contract_models.py`.
