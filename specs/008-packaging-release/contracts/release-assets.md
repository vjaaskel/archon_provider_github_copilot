# Contract: Release assets

A release for tag `<tag>` contains exactly:

| Asset | Platform |
| --- | --- |
| `archon-provider-github-copilot-windows-x64.exe` | Windows x64 |
| `archon-provider-github-copilot-linux-x64` | Linux x64 |
| `archon-provider-github-copilot-linux-arm64` | Linux arm64 |
| `archon-provider-github-copilot-darwin-arm64` | macOS arm64 |
| `checksums.txt` | all of the above |

OS/arch tokens verified against Archon v0.20.2: OS is `linux`, `darwin` or `windows` (so macOS is
`darwin`, not `macos`); arch is `x64` or `arm64`. Asset name is `<executable>-<os>-<arch>` with
`.exe` on Windows. Archon verifies each downloaded asset against `checksums.txt` (`sha256sum`
format, covering the asset names) and a tag lacking the platform's asset cannot install there.
Checksums detect damage only; they do not establish publisher trust.

`checksums.txt` format (`sha256sum` compatible, one line per executable):

```text
<64 hex chars>  archon-provider-github-copilot-linux-x64
```

Verification: `sha256sum -c checksums.txt` (or `shasum -a 256 -c`) passes for every entry.

Publication rule: the release is created only after all four builds succeed and all four assets
plus `checksums.txt` are present. Any failure publishes nothing.

Runtime rule: each executable starts without a Python installation and answers the provider
handshake on stdio; stdout carries only JSON-RPC lines.
