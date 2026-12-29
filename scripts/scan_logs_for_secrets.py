# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Fail when captured logs contain secrets or prompt text that must never be logged."""

import argparse
import sys
from collections.abc import Iterable
from pathlib import Path


def find_leaks(paths: Iterable[Path], needles: Iterable[str]) -> list[tuple[Path, int]]:
    """Return ``(file, needle index)`` pairs for needles found in the given files.

    Needle values are never returned, so the report itself stays secret-free.

    Args:
        paths: Log files to scan.
        needles: Strings that must not appear (tokens, prompt text).

    Returns:
        One entry per file and needle that matched.
    """
    needle_list = [n for n in needles if n]
    leaks: list[tuple[Path, int]] = []
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        leaks.extend(
            (path, i) for i, needle in enumerate(needle_list) if needle in text
        )
    return leaks


def main(argv: list[str] | None = None) -> int:
    """Scan log files and exit non-zero when any needle is found."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path, help="log files to scan")
    parser.add_argument(
        "--needle",
        action="append",
        default=[],
        help="string that must not appear in the logs (repeatable)",
    )
    args = parser.parse_args(argv)
    leaks = find_leaks(args.logs, args.needle)
    for path, index in leaks:
        sys.stderr.write(f"{path}: forbidden string #{index} found\n")
    return 1 if leaks else 0


if __name__ == "__main__":
    sys.exit(main())
