# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""archon-copilot package."""

import logging


def main() -> None:
    """Run the command line entry point."""
    logging.basicConfig(level=logging.INFO)
    logging.getLogger(__name__).info("Hello from archon-copilot!")
