"""Abstract adapter interface — all gateway adapters implement this contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class AdapterResponse:
    """Standardized response from any adapter."""
    text: str
    model_id: str
    model_provider: str
    model_version: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    raw_response: Any = None


@dataclass
class ModelMetadata:
    model_id: str
    model_provider: str
    model_version: str | None = None


@dataclass
class TokenCounts:
    input_tokens: int = 0
    output_tokens: int = 0


class AdapterError(Exception):
    """Raised when an adapter encounters an error calling the LLM provider."""
    def __init__(self, message: str, *, retryable: bool = False, status_code: int | None = None) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


# Pricing per 1M tokens (input, output) in USD — defaults, overridable via set_model_pricing()
_MODEL_PRICING: dict[str, tuple[float, float]] = {
    # Anthropic
    "claude-opus-4-6": (15.0, 75.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5-20251001": (0.80, 4.0),
    # OpenAI
    "gpt-4o": (2.50, 10.0),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4-turbo": (10.0, 30.0),
    "gpt-4": (30.0, 60.0),
}


# Public read-only access for other modules
MODEL_PRICING: dict[str, tuple[float, float]] = _MODEL_PRICING


def set_model_pricing(model_id: str, input_per_1m: float, output_per_1m: float) -> None:
    """Override or add pricing for a model. Use this when prices change."""
    _MODEL_PRICING[model_id] = (input_per_1m, output_per_1m)


class BaseAdapter(ABC):
    """Abstract base class for all gateway/provider adapters."""

    @abstractmethod
    def send_request(
        self,
        prompt: str,
        system: str | None = None,
        model: str | None = None,
        **kwargs: Any,
    ) -> AdapterResponse:
        """Send a request through the gateway and return the response.

        Raises AdapterError on failure (timeout, rate limit, server error, etc.).
        """
        ...

    @abstractmethod
    def get_model_metadata(self, response: Any) -> ModelMetadata:
        """Extract model ID, version, and provider from the gateway response."""
        ...

    @abstractmethod
    def get_token_counts(self, response: Any) -> TokenCounts:
        """Extract input/output token counts from the gateway response."""
        ...

    def calculate_cost(self, model_id: str, input_tokens: int, output_tokens: int) -> float:
        """Calculate USD cost for this request based on model pricing."""
        pricing = _MODEL_PRICING.get(model_id)
        if pricing is None:
            return 0.0
        input_rate, output_rate = pricing
        return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000
