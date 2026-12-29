# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""PyInstaller entry point for the provider executable."""

import sys

from archon_copilot import main

if __name__ == "__main__":
    sys.exit(main())
