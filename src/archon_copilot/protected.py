# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Glob patterns for protected paths, matched after separator normalisation."""

import os
import re
from collections.abc import Iterable
from typing import Any


class ProtectedPatternError(ValueError):
    """A configured protected path pattern is not usable."""


def normalize_separators(text: str) -> str:
    """Return ``text`` with every backslash replaced by a forward slash."""
    return text.replace("\\", "/")


def _class(pattern: str, start: int) -> tuple[str, int]:
    """Translate the ``[...]`` class at ``start``; return it and the next index."""
    end = start + 1
    if end < len(pattern) and pattern[end] in "!^":
        end += 1
    if end < len(pattern) and pattern[end] == "]":
        end += 1
    while end < len(pattern) and pattern[end] != "]":
        end += 1
    if end >= len(pattern):
        raise ProtectedPatternError
    body = pattern[start + 1 : end]
    negate = body[:1] in ("!", "^")
    body = body[1:] if negate else body
    body = body.replace("\\", "\\\\")
    return f"[{'^' if negate else ''}{body}]", end + 1


def _translate(pattern: str) -> str:
    out: list[str] = []
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif char == "*":
            out.append("[^/]*")
            index += 1
        elif char == "?":
            out.append("[^/]")
            index += 1
        elif char == "[":
            translated, index = _class(pattern, index)
            out.append(translated)
        else:
            out.append(re.escape(char))
            index += 1
    return "".join(out)


def _compile(text: Any) -> "re.Pattern[str]":  # noqa: ANN401
    if not isinstance(text, str) or not text or "\0" in text:
        raise ProtectedPatternError
    flags = re.IGNORECASE if os.name == "nt" else 0
    try:
        return re.compile(_translate(normalize_separators(text)), flags | re.DOTALL)
    except re.error as error:
        raise ProtectedPatternError from error


class ProtectedPatterns:
    """Compiled protected path globs; the first matching pattern wins."""

    def __init__(
        self, patterns: tuple[tuple[str, "re.Pattern[str]"], ...] = ()
    ) -> None:
        self._patterns = patterns

    @classmethod
    def parse(cls, items: Iterable[Any]) -> "ProtectedPatterns":
        """Compile ``items`` or raise ``ProtectedPatternError``."""
        return cls(tuple((item, _compile(item)) for item in items))

    def __bool__(self) -> bool:
        """Return whether any pattern is configured."""
        return bool(self._patterns)

    def match(self, candidate: str) -> str | None:
        """Return the text of the first pattern matching ``candidate``, or None."""
        normalized = normalize_separators(candidate)
        for text, regex in self._patterns:
            if regex.fullmatch(normalized):
                return text
        return None
