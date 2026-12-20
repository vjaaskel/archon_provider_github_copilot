# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

from archon_copilot.usage import UsageTotals
from fakes import FakeEvent, usage


def totals(*events: FakeEvent) -> UsageTotals:
    result = UsageTotals()
    for item in events:
        result.add(item.data)
    return result


def test_sums_categories_across_events() -> None:
    result = totals(
        usage(10, 5, cache_read_tokens=2, cache_write_tokens=1, api_call_id="a"),
        usage(20, 7, cache_read_tokens=3),
    ).to_token_usage()

    assert (result.input, result.output) == (30, 12)
    assert (result.cacheRead, result.cacheWrite) == (5, 1)
    assert result.total == 48
    assert result.cost is None
    assert result.calls is not None
    assert [c.responseId for c in result.calls] == ["a", None]


def test_missing_negative_and_non_integer_values_count_as_zero() -> None:
    result = totals(usage(None, -4, cache_read_tokens="x", cache_write_tokens=1.5))

    token_usage = result.to_token_usage()
    assert (token_usage.input, token_usage.output, token_usage.total) == (0, 0, 0)


def test_reasoning_is_tracked_but_not_added_to_total() -> None:
    result = totals(usage(1, 4, reasoning_tokens=3))

    assert result.reasoning == 3
    assert result.to_token_usage().total == 5
