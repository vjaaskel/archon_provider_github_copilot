# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Build the provider as a single native executable with PyInstaller."""

import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "scripts" / "executable_entry.py"
DIST = ROOT / "dist"
EXECUTABLE = "archon-provider-github-copilot"

OS_TOKENS = {"Windows": "windows", "Linux": "linux", "Darwin": "darwin"}
ARCH_TOKENS = {
    "amd64": "x64",
    "x86_64": "x64",
    "arm64": "arm64",
    "aarch64": "arm64",
}


def asset_name() -> str:
    """Return the release asset name for the current platform."""
    os_token = OS_TOKENS.get(platform.system())
    arch_token = ARCH_TOKENS.get(platform.machine().lower())
    if os_token is None or arch_token is None:
        msg = f"unsupported platform: {platform.system()} {platform.machine()}"
        raise RuntimeError(msg)
    suffix = ".exe" if os_token == "windows" else ""  # noqa: S105
    return f"{EXECUTABLE}-{os_token}-{arch_token}{suffix}"


def main() -> int:
    """Run PyInstaller and produce ``dist/<asset name>``."""
    name = asset_name()
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--noconfirm",
        "--name",
        name,
        "--distpath",
        str(DIST),
        "--workpath",
        str(ROOT / "build"),
        "--specpath",
        str(ROOT / "build"),
        "--paths",
        str(ROOT / "src"),
        "--collect-all",
        "copilot",
        str(ENTRY),
    ]
    result = subprocess.run(command, check=False, cwd=ROOT)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
