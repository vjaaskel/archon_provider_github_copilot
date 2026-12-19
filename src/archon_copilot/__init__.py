# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""archon-copilot package."""

import asyncio
import sys

from archon_copilot import server


def main() -> int:
    """Run the provider; exit code 0 on stdin EOF, 1 on startup failure."""
    try:
        return asyncio.run(server.run())
    except Exception as error:  # noqa: BLE001
        # Only the type is reported: messages may carry request content.
        name = type(error).__name__
        sys.stderr.write(f"archon-provider-github-copilot failed: {name}\n")
        return 1
