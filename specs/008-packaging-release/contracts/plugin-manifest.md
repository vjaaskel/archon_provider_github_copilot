# Contract: Plugin manifest

Location: repository root, file `archon-plugin.json` (verified against Archon `v0.20.2`,
`docs-web/.../guides/publishing-plugins.md`). `archon plugin add` reads it from the tagged commit.

Required content:

| Key | Value |
| --- | --- |
| `schemaVersion` | `1` |
| `kind` | `provider` |
| `name` | `github-copilot` |
| `description` | short text |
| `executable` | `archon-provider-github-copilot` |
| `compatibility.archon` | `>=0.19.0` |

The provider id is the executable suffix (`github-copilot`) and must equal the `id` in the
descriptor the executable returns. `companions` is optional and not used.

Install command: `archon plugin add owner/repo[@tag]` (no tag selects the latest GitHub release).
Restart a running Archon server after install or update.

Behaviour required of the manifest:

- Install on an older Archon is rejected as incompatible.
- Archon selects the release asset by OS and architecture using the naming in
  [release-assets.md](release-assets.md).
- An unsupported platform (for example macOS Intel) is reported as unsupported, never installs a
  wrong binary.
