# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""A conservative permission handler until the permission feature exists.

It approves only reads of paths inside the session's working directory and
rejects everything else. It never approves blindly.
"""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

_READ_KIND = "read"
_REJECTION = "Only reads inside the working directory are allowed."


def _inside(path: str, root: Path) -> bool:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = Path(os.path.realpath(candidate))
    return resolved == root or root in resolved.parents


def make_permission_handler(
    cwd: str,
) -> Callable[[Any, Any], Any]:
    """Return a handler that allows only reads inside ``cwd``."""
    root = Path(os.path.realpath(cwd))

    def handle(request: Any, invocation: Any) -> Any:  # noqa: ANN401, ARG001
        # Imported here: the SDK import is slow and only needed when asked.
        from copilot.rpc import (  # noqa: PLC0415
            PermissionDecisionApproveOnce,
            PermissionDecisionReject,
        )

        path = getattr(request, "path", None)
        allowed = (
            getattr(request, "kind", None) == _READ_KIND
            and isinstance(path, str)
            and getattr(request, "managed_approval_required", None) is not True
            and _inside(path, root)
        )
        if allowed:
            return PermissionDecisionApproveOnce()
        return PermissionDecisionReject(feedback=_REJECTION)

    return handle
