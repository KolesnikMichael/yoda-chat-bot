"""Async façade for OpenRouter embeddings (OpenAI-compatible API)."""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"


class EmbeddingsApi:
    def __init__(
        self,
        api_key: str,
        base_url: str = _DEFAULT_BASE_URL,
        *,
        provider_id: str = "openrouter",
        on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._provider_id = provider_id
        self._on_http_error = on_http_error

    async def embed(self, model_name: str, texts: list[str]) -> list[list[float]]:
        url = f"{self._base_url}/embeddings"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": model_name,
            "input": texts,
        }
        timeout = httpx.Timeout(120.0, connect=30.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, json=payload, headers=headers)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            body = response.text[:2000]
            logger.error("Embeddings HTTP %s: %s", response.status_code, body)
            if self._on_http_error is not None:
                await self._on_http_error(
                    self._provider_id, model_name, response.status_code,
                )
            raise ValueError(
                f"Embeddings request failed: {response.status_code}"
            ) from e

        try:
            data = response.json()
        except ValueError as err:
            body = response.text[:2000]
            logger.error("Embeddings parse failure: %s", body)
            raise ValueError("Embeddings response is not valid JSON") from err

        try:
            items = data["data"]
            sorted_items = sorted(items, key=lambda item: item["index"])
            return [item["embedding"] for item in sorted_items]
        except (KeyError, TypeError, IndexError) as err:
            raise ValueError(
                f"Unexpected embeddings response shape: {data!r}"
            ) from err
