# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Unattended tool permission policy: a working-directory boundary, protected paths.

Every tool call is decided here, never prompted. Failure to evaluate a call
means denial. The protected-path check inspects tool arguments only; it is a
tripwire, not a security barrier.
"""

import json
import os
import posixpath
import re
import shlex
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

from archon_copilot.protected import ProtectedPatterns, normalize_separators

MAX_DEPTH = 16
_SPLIT = re.compile(r"""[\s;|&<>()='"`,]+""")
_PATH_KEYS = frozenset(
    {
        "path",
        "paths",
        "file",
        "files",
        "filename",
        "dir",
        "directory",
        "cwd",
        "workdir",
        "workingdirectory",
    }
)
_PATH_KINDS = {"read": "path", "write": "file_name"}


class DenialReason(StrEnum):
    """Why a tool call was refused; the only reasons ever logged."""

    OUTSIDE_WORKING_DIRECTORY = "outside_working_directory"
    PROTECTED_PATH = "protected_path"
    UNEVALUABLE = "unevaluable"


_FEEDBACK = {
    DenialReason.OUTSIDE_WORKING_DIRECTORY: (
        "Access outside the working directory is not allowed."
    ),
    DenialReason.PROTECTED_PATH: "Access to a protected path is not allowed.",
    DenialReason.UNEVALUABLE: "This tool call cannot be evaluated and is not allowed.",
}


@dataclass(frozen=True)
class Decision:
    """The outcome of evaluating one tool call."""

    allowed: bool
    reason: DenialReason | None = None
    pattern: str | None = None


ALLOW = Decision(allowed=True)


def _deny(reason: DenialReason, pattern: str | None = None) -> Decision:
    return Decision(allowed=False, reason=reason, pattern=pattern)


class _UnevaluableError(Exception):
    """The arguments cannot be examined, so the call is denied."""


def _is_path_key(key: str | None) -> bool:
    if key is None:
        return False
    name = key.lower().replace("_", "").replace("-", "")
    return name in _PATH_KEYS or name.endswith(("path", "paths"))


def _strings(
    value: Any,  # noqa: ANN401
    key: str | None = None,
    depth: int = 0,
) -> Iterator[tuple[str, bool]]:
    """Yield every string in ``value`` with whether its key names a path."""
    if depth > MAX_DEPTH:
        raise _UnevaluableError
    if isinstance(value, str):
        yield value, _is_path_key(key)
    elif isinstance(value, dict):
        for name, item in value.items():
            if not isinstance(name, str):
                raise _UnevaluableError
            yield from _strings(item, name, depth + 1)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _strings(item, key, depth + 1)
    elif value is not None and not isinstance(value, bool | int | float):
        raise _UnevaluableError


def _tokens(text: str) -> list[str]:
    found: dict[str, None] = {}
    try:
        pieces = shlex.split(text, posix=False)
    except ValueError:
        pieces = text.split()
    for piece in (*pieces, *_SPLIT.split(text)):
        stripped = piece.strip("'\"")
        if stripped:
            found[stripped] = None
    return list(found)


class PathPolicy:
    """Decides tool calls against the working directory and protected patterns."""

    def __init__(self, root: str, protected: ProtectedPatterns | None = None) -> None:
        self._root = Path(os.path.normcase(os.path.realpath(root)))
        self._protected = protected or ProtectedPatterns()

    def check_path(self, path: str) -> Decision:
        """Decide access to one path: protected first, then the directory boundary."""
        try:
            hit = self._protected_hit(path, resolve=True)
            outside = self._outside(path)
        except (ValueError, OSError):
            return _deny(DenialReason.UNEVALUABLE)
        if hit is not None:
            return _deny(DenialReason.PROTECTED_PATH, hit)
        if outside:
            return _deny(DenialReason.OUTSIDE_WORKING_DIRECTORY)
        return ALLOW

    def check_args(self, tool: str, args: object) -> Decision:  # noqa: ARG002
        """Decide a tool call from its arguments; ``tool`` is not examined."""
        try:
            items = list(_strings(self._document(args)))
            for text, _ in items:
                hit = self._protected_hit(text, resolve=False, tokens=True)
                if hit is not None:
                    return _deny(DenialReason.PROTECTED_PATH, hit)
            for text, is_path in items:
                if is_path:
                    decision = self.check_path(text)
                    if not decision.allowed:
                        return decision
        except (_UnevaluableError, ValueError, OSError):
            return _deny(DenialReason.UNEVALUABLE)
        return ALLOW

    def check_permission(self, request: object) -> Decision:
        """Decide a Copilot permission request per its kind."""
        kind = getattr(request, "kind", None)
        if getattr(request, "managed_approval_required", None) is True:
            return _deny(DenialReason.UNEVALUABLE)
        try:
            if kind in _PATH_KINDS:
                return self._file_request(request, _PATH_KINDS[kind])
            if kind == "shell":
                return self._shell_request(request)
        except (_UnevaluableError, ValueError, OSError):
            pass
        return _deny(DenialReason.UNEVALUABLE)

    def _file_request(self, request: object, attribute: str) -> Decision:
        path = getattr(request, attribute, None)
        if not isinstance(path, str):
            raise _UnevaluableError
        return self.check_path(path)

    def _shell_request(self, request: object) -> Decision:
        command = getattr(request, "full_command_text", None)
        paths = getattr(request, "possible_paths", None)
        if not isinstance(command, str) or not isinstance(paths, list | tuple):
            raise _UnevaluableError
        if not all(isinstance(path, str) for path in paths):
            raise _UnevaluableError
        hit = self._protected_hit(command, resolve=False, tokens=True)
        if hit is not None:
            return _deny(DenialReason.PROTECTED_PATH, hit)
        for path in paths:
            decision = self.check_path(path)
            if not decision.allowed:
                return decision
        return ALLOW

    @staticmethod
    def _document(args: object) -> object:
        if isinstance(args, str):
            try:
                return json.loads(args)
            except ValueError as error:
                raise _UnevaluableError from error
        return args

    def _outside(self, text: str) -> bool:
        resolved = Path(
            os.path.normcase(os.path.realpath(self._root / normalize_separators(text)))
        )
        return resolved != self._root and self._root not in resolved.parents

    def _candidates(self, text: str, *, resolve: bool) -> list[str]:
        """Return the spellings of ``text`` that a pattern may match."""
        found = [normalize_separators(text)]
        joined = str(self._root / normalize_separators(text))
        absolute = os.path.realpath(joined) if resolve else os.path.normpath(joined)
        found.append(normalize_separators(absolute))
        try:
            relative = Path(os.path.normcase(absolute)).relative_to(self._root)
        except ValueError:
            pass
        else:
            found.append(posixpath.normpath(relative.as_posix()))
        return found

    def _protected_hit(
        self, text: str, *, resolve: bool, tokens: bool = False
    ) -> str | None:
        if not self._protected:
            return None
        pieces = [text, *_tokens(text)] if tokens else [text]
        for index, piece in enumerate(pieces):
            whole = index == 0
            for candidate in self._candidates(piece, resolve=resolve and whole):
                hit = self._protected.match(candidate)
                if hit is not None:
                    return hit
        return None


class DenialSink(Protocol):
    """Receives one entry per denied tool call."""

    async def emit_denial(self, tool: str, reason: str, pattern: str | None) -> None:
        """Record a denial."""


class DenialReporter:
    """Logs each denial once, even when both hooks see the same tool call."""

    def __init__(self, sink: DenialSink) -> None:
        self._sink = sink
        self._reported: set[str] = set()

    async def report(
        self, tool: str, decision: Decision, call_id: str | None = None
    ) -> None:
        """Log ``decision`` unless ``call_id`` was already reported."""
        if decision.reason is None:
            return
        if call_id:
            if call_id in self._reported:
                return
            self._reported.add(call_id)
        protected = decision.reason is DenialReason.PROTECTED_PATH
        await self._sink.emit_denial(
            tool, decision.reason.value, decision.pattern if protected else None
        )


def _call_id(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def make_permission_handler(
    policy: PathPolicy, reporter: DenialReporter | None = None
) -> Callable[[Any, Any], Awaitable[Any]]:
    """Return the ``on_permission_request`` handler backed by ``policy``."""

    async def handle(request: Any, invocation: Any) -> Any:  # noqa: ANN401, ARG001
        # Imported here: the SDK import is slow and only needed when asked.
        from copilot.rpc import (  # noqa: PLC0415
            PermissionDecisionApproveOnce,
            PermissionDecisionReject,
        )

        decision = policy.check_permission(request)
        if decision.reason is None:
            return PermissionDecisionApproveOnce()
        if reporter is not None:
            tool = getattr(request, "kind", None)
            await reporter.report(
                tool if isinstance(tool, str) else "unknown",
                decision,
                _call_id(getattr(request, "tool_call_id", None)),
            )
        return PermissionDecisionReject(feedback=_FEEDBACK[decision.reason])

    return handle


def make_pre_tool_use_hook(
    policy: PathPolicy, reporter: DenialReporter | None = None
) -> Callable[[Any, Any], Awaitable[dict[str, str] | None]]:
    """Return the ``on_pre_tool_use`` hook backed by ``policy``."""

    async def hook(hook_input: Any, invocation: Any) -> dict[str, str] | None:  # noqa: ANN401, ARG001
        data = hook_input if isinstance(hook_input, dict) else {}
        tool = data.get("toolName")
        tool_name = tool if isinstance(tool, str) else "unknown"
        decision = policy.check_args(tool_name, data.get("toolArgs"))
        if decision.reason is None:
            return None
        if reporter is not None:
            await reporter.report(tool_name, decision, _call_id(data.get("toolCallId")))
        return {
            "permissionDecision": "deny",
            "permissionDecisionReason": _FEEDBACK[decision.reason],
        }

    return hook
