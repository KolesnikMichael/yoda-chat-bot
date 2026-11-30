import json
import logging

import httpx
import pytest
from pydantic import BaseModel

from yoda.api.openrouter_api import OpenRouterApi


class _TinyModel(BaseModel):
    answer: str


def _patch_client(monkeypatch: pytest.MonkeyPatch, content: object, captured: dict) -> None:
    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict:
            return {"choices": [{"message": {"content": content}}]}

        text = ""

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(
            self, url: str, json: dict | None = None, headers: dict | None = None
        ) -> FakeResponse:
            captured["url"] = url
            captured["body"] = json
            captured["headers"] = headers
            return FakeResponse()

    monkeypatch.setattr("yoda.api.openrouter_api.httpx.AsyncClient", FakeClient)


@pytest.mark.asyncio
async def test_openrouter_api_complete_chat_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict = {}

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "A cat."}}]}

        text = ""

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(
            self, url: str, json: dict | None = None, headers: dict | None = None
        ) -> FakeResponse:
            captured["url"] = url
            captured["body"] = json
            captured["headers"] = headers
            return FakeResponse()

    monkeypatch.setattr(
        "yoda.api.openrouter_api.httpx.AsyncClient",
        FakeClient,
    )

    api = OpenRouterApi(api_key="sk-test", base_url="https://openrouter.ai/api/v1")
    out = await api.complete_chat_async(
        "google/gemma-4-31b-it:free",
        [{"role": "user", "content": "hi"}],
    )

    assert out == "A cat."
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["body"]["model"] == "google/gemma-4-31b-it:free"
    assert captured["headers"]["Authorization"] == "Bearer sk-test"


@pytest.mark.asyncio
async def test_openrouter_api_strips_base_url_trailing_slash(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict = {}

    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict:
            return {"choices": [{"message": {"content": "x"}}]}

        text = ""

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(
            self, url: str, json: dict | None = None, headers: dict | None = None
        ) -> FakeResponse:
            captured["url"] = url
            return FakeResponse()

    monkeypatch.setattr(
        "yoda.api.openrouter_api.httpx.AsyncClient",
        FakeClient,
    )

    api = OpenRouterApi(api_key="k", base_url="https://example.com/api/v1/")
    await api.complete_chat_async("m", [])
    assert captured["url"] == "https://example.com/api/v1/chat/completions"


@pytest.mark.asyncio
async def test_openrouter_api_missing_content_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        status_code = 200

        def raise_for_status(self) -> None:
            pass

        def json(self) -> dict:
            return {"choices": [{"message": {"content": None}}]}

        text = ""

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(
            self, url: str, json: dict | None = None, headers: dict | None = None
        ) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr(
        "yoda.api.openrouter_api.httpx.AsyncClient",
        FakeClient,
    )

    api = OpenRouterApi(api_key="k")
    with pytest.raises(ValueError, match="empty message content"):
        await api.complete_chat_async("m", [])


@pytest.mark.asyncio
async def test_openrouter_parse_chat_validates_json_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict = {}
    _patch_client(monkeypatch, '{"answer": "yes"}', captured)
    api = OpenRouterApi(api_key="sk-test")
    parsed = await api.parse_chat_async(
        "qwen/qwen3.8-27b:free",
        [{"role": "user", "content": "hi"}],
        _TinyModel,
    )
    assert parsed == _TinyModel(answer="yes")
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert captured["body"]["model"] == "qwen/qwen3.8-27b:free"


@pytest.mark.asyncio
async def test_openrouter_parse_chat_invalid_json_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_client(monkeypatch, "not-json", {})
    api = OpenRouterApi(api_key="sk-test")
    with pytest.raises(json.JSONDecodeError):
        await api.parse_chat_async("m", [], _TinyModel)


@pytest.mark.asyncio
async def test_openrouter_parse_chat_non_string_content_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_client(monkeypatch, ["not", "a", "string"], {})
    api = OpenRouterApi(api_key="sk-test")
    with pytest.raises(ValueError, match=r"^OpenRouter structured content is not a string$"):
        await api.parse_chat_async("m", [], _TinyModel)


def _http_error_client(monkeypatch: pytest.MonkeyPatch, status_code: int, body: str) -> None:
    class FakeResponse:
        def __init__(self) -> None:
            self.status_code = status_code
            self.text = body

        def raise_for_status(self) -> None:
            request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
            raise httpx.HTTPStatusError(
                "error",
                request=request,
                response=httpx.Response(status_code, request=request, text=body),
            )

        def json(self) -> dict:
            return {}

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> FakeResponse:
            return FakeResponse()

    monkeypatch.setattr("yoda.api.openrouter_api.httpx.AsyncClient", FakeClient)


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["complete_chat_async", "parse_chat_async"])
async def test_openrouter_on_http_error_reports_status_then_raises(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    method: str,
) -> None:
    _http_error_client(monkeypatch, 401, "invalid api key secret-body")
    reported: list[tuple[str, str, int]] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    api = OpenRouterApi(api_key="sk-test", provider_id="selectel", on_http_error=on_http_error)
    with caplog.at_level(logging.ERROR), pytest.raises(ValueError, match="OpenRouter request failed: 401"):
        if method == "complete_chat_async":
            await api.complete_chat_async("qwen/qwen3.6-35b-a3b", [])
        else:
            await api.parse_chat_async("qwen/qwen3.6-35b-a3b", [], _TinyModel)

    assert reported == [("selectel", "qwen/qwen3.6-35b-a3b", 401)]
    assert "OpenRouter HTTP 401" in caplog.text
    assert api._provider_id == "selectel"


@pytest.mark.asyncio
async def test_openrouter_on_http_error_defaults_provider_and_skips_transport_failures(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reported: list[tuple] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> object:
            raise httpx.ConnectError("dns failed")

    monkeypatch.setattr("yoda.api.openrouter_api.httpx.AsyncClient", FakeClient)
    api = OpenRouterApi(api_key="sk-test", on_http_error=on_http_error)
    assert api._provider_id == "openrouter"
    assert api._on_http_error is on_http_error
    with pytest.raises(httpx.ConnectError):
        await api.complete_chat_async("m", [])
    assert reported == []


@pytest.mark.asyncio
async def test_openrouter_on_http_error_skips_malformed_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reported: list[tuple] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    _patch_client(monkeypatch, "not-json", {})
    api = OpenRouterApi(api_key="sk-test", on_http_error=on_http_error)
    with pytest.raises(json.JSONDecodeError):
        await api.parse_chat_async("m", [], _TinyModel)
    assert reported == []
