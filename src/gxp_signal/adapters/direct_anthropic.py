"""Direct Anthropic adapter — wraps the anthropic Python SDK."""

from __future__ import annotations

from typing import Any

from .base import AdapterError, AdapterResponse, BaseAdapter, ModelMetadata, TokenCounts


class DirectAnthropicAdapter(BaseAdapter):
    """Adapter for direct Anthropic API calls via the anthropic Python SDK."""

    def __init__(self, api_key: str | None = None, default_model: str = "claude-sonnet-4-6") -> None:
        try:
            import anthropic
        except ImportError:
            raise ImportError(
                "The anthropic package is required for DirectAnthropicAdapter. "
                "Install it with: pip install gxp-signal[anthropic]"
            )
        self._client = anthropic.Anthropic(api_key=api_key)
        self._anthropic = anthropic  # keep reference for exception types
        self._default_model = default_model

    def send_request(
        self,
        prompt: str,
        system: str | None = None,
        model: str | None = None,
        **kwargs: Any,
    ) -> AdapterResponse:
        """Send a request to the Anthropic API."""
        model_id = model or self._default_model
        max_tokens = kwargs.pop("max_tokens", 4096)

        messages = [{"role": "user", "content": prompt}]

        create_kwargs: dict[str, Any] = {
            "model": model_id,
            "max_tokens": max_tokens,
            "messages": messages,
        }
        if system:
            create_kwargs["system"] = system
        create_kwargs.update(kwargs)

        try:
            response = self._client.messages.create(**create_kwargs)
        except self._anthropic.RateLimitError as e:
            raise AdapterError(f"Anthropic rate limit: {e}", retryable=True, status_code=429) from e
        except self._anthropic.APIStatusError as e:
            retryable = e.status_code in (429, 500, 502, 503, 529)
            raise AdapterError(f"Anthropic API error: {e}", retryable=retryable, status_code=e.status_code) from e
        except self._anthropic.APIConnectionError as e:
            raise AdapterError(f"Anthropic connection error: {e}", retryable=True) from e
        except self._anthropic.APITimeoutError as e:
            raise AdapterError(f"Anthropic timeout: {e}", retryable=True) from e

        metadata = self.get_model_metadata(response)
        tokens = self.get_token_counts(response)

        text = ""
        for block in response.content:
            if hasattr(block, "text"):
                text += block.text

        return AdapterResponse(
            text=text,
            model_id=metadata.model_id,
            model_provider=metadata.model_provider,
            model_version=metadata.model_version,
            input_tokens=tokens.input_tokens,
            output_tokens=tokens.output_tokens,
            raw_response=response,
        )

    def get_model_metadata(self, response: Any) -> ModelMetadata:
        return ModelMetadata(
            model_id=response.model,
            model_provider="anthropic",
            model_version=None,
        )

    def get_token_counts(self, response: Any) -> TokenCounts:
        return TokenCounts(
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )
