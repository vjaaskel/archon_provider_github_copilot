# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

import os

import pytest

from archon_copilot.protected import ProtectedPatternError, ProtectedPatterns


def match(pattern: str, candidate: str) -> str | None:
    return ProtectedPatterns.parse([pattern]).match(candidate)


def test_double_star_spans_directories() -> None:
    pattern = "inventories/**/hosts*"

    assert match(pattern, "inventories/prod/hosts.yml") == pattern
    assert match(pattern, "inventories/a/b/hosts") == pattern
    assert match(pattern, "inventories/hosts") == pattern
    assert match(pattern, "other/hosts") is None


def test_star_and_question_mark_stay_in_one_segment() -> None:
    assert match("a/*.txt", "a/b.txt") == "a/*.txt"
    assert match("a/*.txt", "a/b/c.txt") is None
    assert match("a/?.txt", "a/b.txt") == "a/?.txt"
    assert match("a/?.txt", "a/bb.txt") is None


def test_character_classes() -> None:
    assert match("k[0-9].key", "k7.key") == "k[0-9].key"
    assert match("k[!0-9].key", "k7.key") is None
    assert match("k[!0-9].key", "ka.key") == "k[!0-9].key"


def test_either_separator_matches() -> None:
    assert match("a\\b\\*.txt", "a/b/c.txt") == "a\\b\\*.txt"
    assert match("a/b/*.txt", "a\\b\\c.txt") == "a/b/*.txt"


def test_case_folds_only_on_windows() -> None:
    expected = "Secrets/*" if os.name == "nt" else None

    assert match("Secrets/*", "secrets/key") == expected


def test_first_matching_pattern_wins() -> None:
    patterns = ProtectedPatterns.parse(["x/*", "x/y*"])

    assert patterns.match("x/yy") == "x/*"
    assert patterns.match("z") is None


@pytest.mark.parametrize("bad", [None, 3, "", "a\0b", "a[b"])
def test_invalid_patterns_are_rejected(bad: object) -> None:
    with pytest.raises(ProtectedPatternError):
        ProtectedPatterns.parse([bad])
