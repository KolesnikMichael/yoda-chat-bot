import httpx
import pytest
from tavily.errors import (
    BadRequestError,
    ForbiddenError,
    InvalidAPIKeyError,
    TimeoutError,
    UsageLimitExceededError,
)

from yoda.api.tavily_api import TavilyApi


def _transport(status_code: int | None, *, error: Exception | None = None) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if error is not None:
            raise error
        assert status_code is not None
        return httpx.Response(status_code, json={"detail": {"error": "nope"}})

    return httpx.MockTransport(handler)


async def _call(api: TavilyApi, operation: str) -> dict:
    if operation == "search":
        return await api.search("query text")
    return await api.extract(["https://example.com/secret"])


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["search", "extract"])
@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (400, BadRequestError),
        (401, InvalidAPIKeyError),
        (403, ForbiddenError),
        (404, httpx.HTTPStatusError),
        (429, UsageLimitExceededError),
        (432, ForbiddenError),
        (433, ForbiddenError),
        (500, httpx.HTTPStatusError),
    ],
)
async def test_tavily_on_http_error_reports_status_and_reraises(
    operation: str,
    status_code: int,
    error_type: type[Exception],
) -> None:
    reported: list[tuple[str, str, int]] = []

    async def on_http_error(provider: str, locator: str, code: int) -> None:
        reported.append((provider, locator, code))

    transport = _transport(status_code)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.tavily.com") as client:
        api = TavilyApi(api_key="tvly-test", on_http_error=on_http_error, http_client=client)
        with pytest.raises(error_type):
            await _call(api, operation)

    assert reported == [("tavily", operation, status_code)]


@pytest.mark.asyncio
async def test_tavily_default_client_attaches_response_hook() -> None:
    api = TavilyApi(api_key="tvly-test")
    http_client = api._client._client
    try:
        assert api._on_response in http_client.event_hooks["response"]
    finally:
        await http_client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [httpx.TimeoutException("timed out"), httpx.ConnectError("dns")],
)
async def test_tavily_on_http_error_skips_transport_failures(error: Exception) -> None:
    reported: list[tuple] = []

    async def on_http_error(provider: str, locator: str, code: int) -> None:
        reported.append((provider, locator, code))

    transport = _transport(None, error=error)
    async with httpx.AsyncClient(transport=transport, base_url="https://api.tavily.com") as client:
        api = TavilyApi(api_key="tvly-test", on_http_error=on_http_error, http_client=client)
        expected = TimeoutError if isinstance(error, httpx.TimeoutException) else httpx.ConnectError
        with pytest.raises(expected):
            await api.search("query")
    assert reported == []
