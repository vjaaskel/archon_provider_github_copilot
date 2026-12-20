# Copyright (c) 2026 Ville Jääskeläinen.
# This file is part of the archon-copilot.
# Licensed under the MIT License; see the repository LICENSE file.

"""Per-turn token usage summed over every ``assistant.usage`` event."""

from dataclasses import dataclass, field
from typing import Any

from archon_copilot.contract_models import Call, TokenUsage


def _count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


@dataclass
class UsageTotals:
    """Token totals of one turn; the SDK ``cost`` is never read."""

    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write: int = 0
    reasoning: int = 0
    calls: list[Call] = field(default_factory=list)

    def add(self, data: Any) -> None:  # noqa: ANN401
        """Add the usage of one model call."""
        input_tokens = _count(getattr(data, "input_tokens", None))
        output_tokens = _count(getattr(data, "output_tokens", None))
        cache_read = _count(getattr(data, "cache_read_tokens", None))
        cache_write = _count(getattr(data, "cache_write_tokens", None))
        self.input += input_tokens
        self.output += output_tokens
        self.cache_read += cache_read
        self.cache_write += cache_write
        self.reasoning += _count(getattr(data, "reasoning_tokens", None))
        model = getattr(data, "model", None)
        response_id = getattr(data, "api_call_id", None)
        self.calls.append(
            Call(
                responseId=response_id if isinstance(response_id, str) else None,
                model=model if isinstance(model, str) else None,
                input=input_tokens,
                output=output_tokens,
                cacheRead=cache_read,
                cacheWrite=cache_write,
            )
        )

    def to_token_usage(self) -> TokenUsage:
        """Return the contract token usage."""
        return TokenUsage(
            input=self.input,
            output=self.output,
            cacheRead=self.cache_read,
            cacheWrite=self.cache_write,
            total=self.input + self.output + self.cache_read + self.cache_write,
            calls=list(self.calls),
        )
