# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Write ``checksums.txt`` (``sha256sum`` format) for the release executables."""

import hashlib
import sys
from pathlib import Path

EXECUTABLE = "archon-provider-github-copilot"
EXPECTED_ASSETS = (
    f"{EXECUTABLE}-darwin-arm64",
    f"{EXECUTABLE}-linux-arm64",
    f"{EXECUTABLE}-linux-x64",
    f"{EXECUTABLE}-windows-x64.exe",
)
CHECKSUMS_NAME = "checksums.txt"


def make_checksums(directory: Path) -> Path:
    """Write ``checksums.txt`` for the expected assets found in ``directory``.

    Args:
        directory: Directory holding the four release executables.

    Returns:
        The path of the written ``checksums.txt``.

    Raises:
        FileNotFoundError: If any expected asset is missing.
    """
    missing = [name for name in EXPECTED_ASSETS if not (directory / name).is_file()]
    if missing:
        msg = f"missing release assets: {', '.join(missing)}"
        raise FileNotFoundError(msg)
    lines = [
        f"{hashlib.sha256((directory / name).read_bytes()).hexdigest()}  {name}\n"
        for name in sorted(EXPECTED_ASSETS)
    ]
    output = directory / CHECKSUMS_NAME
    output.write_text("".join(lines), encoding="utf-8", newline="\n")
    return output


def main() -> int:
    """Run the CLI: ``make_checksums.py <directory>``."""
    if len(sys.argv) != 2:  # noqa: PLR2004
        sys.stderr.write("usage: make_checksums.py <directory>\n")
        return 2
    try:
        make_checksums(Path(sys.argv[1]))
    except FileNotFoundError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
