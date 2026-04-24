"""Direct OpenAI adapter — wraps the openai Python SDK."""

from __future__ import annotations

from typing import Any

from .base import AdapterError, AdapterResponse, BaseAdapter, ModelMetadata, TokenCounts


class DirectOpenAIAdapter(BaseAdapter):
    """Adapter for direct OpenAI API calls via the openai Python SDK."""

    def __init__(self, api_key: str | None = None, default_model: str = "gpt-4o") -> None:
        try:
            import openai
        except ImportError:
            raise ImportError(
                "The openai package is required for DirectOpenAIAdapter. "
                "Install it with: pip install gxp-signal[openai]"
            )
        self._client = openai.OpenAI(api_key=api_key)
        self._openai = openai  # keep reference for exception types
        self._default_model = default_model

    def send_request(
        self,
        prompt: str,
        system: str | None = None,
        model: str | None = None,
        **kwargs: Any,
    ) -> AdapterResponse:
        """Send a request to the OpenAI API."""
        model_id = model or self._default_model

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        create_kwargs: dict[str, Any] = {
            "model": model_id,
            "messages": messages,
        }
        create_kwargs.update(kwargs)

        try:
            response = self._client.chat.completions.create(**create_kwargs)
        except self._openai.RateLimitError as e:
            raise AdapterError(f"OpenAI rate limit: {e}", retryable=True, status_code=429) from e
        except self._openai.APIStatusError as e:
            retryable = e.status_code in (429, 500, 502, 503)
            raise AdapterError(f"OpenAI API error: {e}", retryable=retryable, status_code=e.status_code) from e
        except self._openai.APIConnectionError as e:
            raise AdapterError(f"OpenAI connection error: {e}", retryable=True) from e
        except self._openai.APITimeoutError as e:
            raise AdapterError(f"OpenAI timeout: {e}", retryable=True) from e

        metadata = self.get_model_metadata(response)
        tokens = self.get_token_counts(response)

        text = response.choices[0].message.content or ""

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
            model_provider="openai",
            model_version=None,
        )

    def get_token_counts(self, response: Any) -> TokenCounts:
        usage = response.usage
        if usage is None:
            return TokenCounts()
        return TokenCounts(
            input_tokens=usage.prompt_tokens or 0,
            output_tokens=usage.completion_tokens or 0,
        )
