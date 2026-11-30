"""Async façade for Cloudflare Workers AI text-to-image (Flux Schnell)."""

import base64
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

_MODEL = "@cf/black-forest-labs/flux-1-schnell"


class CloudflareApi:
    def __init__(
        self,
        account_id: str,
        api_token: str,
        *,
        on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None,
    ) -> None:
        if not account_id or not api_token:
            raise ValueError("Cloudflare account_id and api_token are required")
        self._url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{account_id}/ai/run/{_MODEL}"
        )
        self._api_token = api_token
        self._on_http_error = on_http_error

    async def generate_image_bytes(self, prompt: str, *, steps: int = 4) -> bytes:
        headers: dict[str, str] = {
            "Authorization": f"Bearer {self._api_token}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {"prompt": prompt, "steps": steps}
        timeout = httpx.Timeout(120.0, connect=30.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(self._url, json=payload, headers=headers)
            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                if self._on_http_error is not None:
                    await self._on_http_error(
                        "cloudflare",
                        _MODEL,
                        exc.response.status_code,
                    )
                raise
            content_type = response.headers.get("content-type", "")
            if content_type.startswith("image/"):
                return response.content
            body = response.json()
            if body.get("success") is False:
                raise ValueError(
                    f"Cloudflare Workers AI error: {body.get('errors')!r}"
                )
            return _decode_image(body)


def _decode_image(body: dict[str, Any]) -> bytes:
    result = body.get("result", body)
    image_b64 = result.get("image") if isinstance(result, dict) else result
    if not isinstance(image_b64, str) or not image_b64:
        preview = repr(body)
        if len(preview) > 300:
            preview = preview[:300] + "..."
        raise ValueError(f"Unexpected Cloudflare response: {preview}")
    return base64.b64decode(image_b64)
