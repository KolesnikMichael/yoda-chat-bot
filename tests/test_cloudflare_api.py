import base64

import httpx
import pytest

from yoda.api.cloudflare_api import CloudflareApi


def _patch_client(monkeypatch: pytest.MonkeyPatch, response: object, captured: dict) -> None:
    class FakeClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, url: str, json: dict | None = None, headers: dict | None = None):
            captured["url"] = url
            captured["body"] = json
            captured["headers"] = headers
            return response

    monkeypatch.setattr("yoda.api.cloudflare_api.httpx.AsyncClient", FakeClient)


class _JsonResponse:
    def __init__(self, body: dict, content_type: str = "application/json") -> None:
        self._body = body
        self.headers = {"content-type": content_type}
        self.content = b""

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._body


@pytest.mark.asyncio
async def test_cloudflare_decodes_base64_image(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}
    raw = b"\xff\xd8\xffjpeg-bytes"
    _patch_client(
        monkeypatch,
        _JsonResponse({"success": True, "result": {"image": base64.b64encode(raw).decode()}}),
        captured,
    )

    api = CloudflareApi(account_id="acct", api_token="tok")
    out = await api.generate_image_bytes("a green frog", steps=4)

    assert out == raw
    assert captured["url"] == (
        "https://api.cloudflare.com/client/v4/accounts/acct/ai/run/"
        "@cf/black-forest-labs/flux-1-schnell"
    )
    assert captured["headers"]["Authorization"] == "Bearer tok"
    assert captured["body"] == {"prompt": "a green frog", "steps": 4}


@pytest.mark.asyncio
async def test_cloudflare_returns_raw_image_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    class RawResponse:
        headers = {"content-type": "image/jpeg"}
        content = b"\xff\xd8\xffraw"

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            raise AssertionError("raw image must not be parsed as json")

    _patch_client(monkeypatch, RawResponse(), captured)
    api = CloudflareApi(account_id="acct", api_token="tok")
    assert await api.generate_image_bytes("cat") == b"\xff\xd8\xffraw"


@pytest.mark.asyncio
async def test_cloudflare_raises_on_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_client(
        monkeypatch,
        _JsonResponse({"success": False, "errors": [{"code": 3036, "message": "quota"}]}),
        {},
    )
    api = CloudflareApi(account_id="acct", api_token="tok")
    with pytest.raises(ValueError, match="quota"):
        await api.generate_image_bytes("cat")


@pytest.mark.asyncio
async def test_cloudflare_raises_on_unexpected_body(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_client(monkeypatch, _JsonResponse({"success": True, "result": {}}), {})
    api = CloudflareApi(account_id="acct", api_token="tok")
    with pytest.raises(ValueError, match="Unexpected Cloudflare response"):
        await api.generate_image_bytes("cat")


@pytest.mark.asyncio
async def test_cloudflare_on_http_error_reports_status_and_reraises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request = httpx.Request("POST", "https://api.cloudflare.com/ai")
    response = httpx.Response(403, request=request, text="forbidden")
    reported: list[tuple[str, str, int]] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    class HttpErrorResponse:
        status_code = 403
        headers = {"content-type": "application/json"}
        content = b""
        text = "forbidden"

        def raise_for_status(self) -> None:
            raise httpx.HTTPStatusError("403", request=request, response=response)

        def json(self) -> dict:
            raise AssertionError("http error body is not parsed")

    _patch_client(monkeypatch, HttpErrorResponse(), {})
    api = CloudflareApi(account_id="acct", api_token="tok", on_http_error=on_http_error)
    with pytest.raises(httpx.HTTPStatusError):
        await api.generate_image_bytes("cat")
    assert reported == [("cloudflare", "@cf/black-forest-labs/flux-1-schnell", 403)]


@pytest.mark.asyncio
async def test_cloudflare_success_false_does_not_call_on_http_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reported: list[tuple] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    _patch_client(
        monkeypatch,
        _JsonResponse({"success": False, "errors": [{"message": "quota"}]}),
        {},
    )
    api = CloudflareApi(account_id="acct", api_token="tok", on_http_error=on_http_error)
    with pytest.raises(ValueError, match="quota"):
        await api.generate_image_bytes("cat")
    assert reported == []


@pytest.mark.asyncio
async def test_cloudflare_on_http_error_skips_connection_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reported: list[tuple] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    class BoomClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "BoomClient":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, *args: object, **kwargs: object) -> object:
            raise httpx.ConnectError("dns")

    monkeypatch.setattr("yoda.api.cloudflare_api.httpx.AsyncClient", BoomClient)
    api = CloudflareApi(account_id="acct", api_token="tok", on_http_error=on_http_error)
    with pytest.raises(httpx.ConnectError):
        await api.generate_image_bytes("cat")
    assert reported == []


def test_cloudflare_requires_credentials() -> None:
    with pytest.raises(ValueError, match="account_id and api_token"):
        CloudflareApi(account_id="", api_token="tok")
    with pytest.raises(ValueError, match="account_id and api_token"):
        CloudflareApi(account_id="acct", api_token="")
