"""Async facade for Tavily Search and Extract APIs."""

from collections.abc import Awaitable, Callable
from typing import Any

import httpx
from tavily import AsyncTavilyClient


class TavilyApi:
    """Thin wrapper around AsyncTavilyClient for search and URL extraction."""

    def __init__(
        self,
        api_key: str,
        *,
        on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._on_http_error = on_http_error
        if http_client is None:
            http_client = httpx.AsyncClient(event_hooks={"response": [self._on_response]})
        else:
            http_client.event_hooks["response"].append(self._on_response)
        self._client = AsyncTavilyClient(api_key=api_key, client=http_client)

    async def _on_response(self, response: httpx.Response) -> None:
        if response.status_code < 400 or self._on_http_error is None:
            return
        locator = response.request.url.path.strip("/")
        await self._on_http_error("tavily", locator, response.status_code)

    async def search(
        self,
        query: str,
        *,
        max_results: int = 5,
        search_depth: str = "basic",
        topic: str = "general",
        include_domains: list[str] | None = None,
    ) -> dict[str, Any]:
        """Run a Tavily search; returns the raw API response dict."""
        kwargs: dict[str, Any] = {
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "topic": topic,
        }
        if include_domains is not None:
            kwargs["include_domains"] = include_domains
        return await self._client.search(**kwargs)

    async def extract(self, urls: list[str]) -> dict[str, Any]:
        """Extract content from URLs; returns the raw API response dict."""
        return await self._client.extract(urls=urls)
