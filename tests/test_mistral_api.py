import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from mistralai.client.errors import MistralError
from pydantic import BaseModel, ValidationError

from yoda.api.mistral_api import (
    MistralApi,
    _format_debug_exchange_md,
    _write_debug_exchange,
)


class _StructuredModel(BaseModel):
    value: str


def test_format_debug_exchange_md_multiline_messages_and_pretty_json_response() -> None:
    md = _format_debug_exchange_md(
        timestamp="2026-07-20T10:00:00.123Z",
        method="parse_chat_async",
        model="mistral-small",
        messages=[
            {"role": "system", "content": "line one\nline two"},
            {"role": "user", "content": "Привет"},
        ],
        response='{"answer": "да"}',
    )

    assert md.startswith("# 2026-07-20T10:00:00.123Z | parse_chat_async | mistral-small")
    assert "## [system]" in md
    assert "line one\nline two" in md
    assert "## [user]" in md
    assert "Привет" in md
    assert "## Response" in md
    assert '{\n  "answer": "да"\n}' in md


def test_write_debug_exchange_creates_md_file(tmp_path: Path) -> None:
    path = _write_debug_exchange(
        tmp_path,
        method="parse_chat_async",
        model="mistral-small",
        messages=[{"role": "user", "content": "Hello"}],
        response='{"answer": "yes"}',
    )

    assert path.parent == tmp_path
    assert re.fullmatch(r"\d{4}_\d{2}_\d{2}-\d{2}_\d{2}_\d{2}-\d{3}\.md", path.name)
    text = path.read_text(encoding="utf-8")
    assert "| parse_chat_async | mistral-small" in text
    assert "## [user]" in text
    assert "Hello" in text
    assert '"answer": "yes"' in text


def test_format_debug_exchange_md_non_json_response() -> None:
    md = _format_debug_exchange_md(
        timestamp="2026-07-20T10:00:00Z",
        method="complete_chat_async",
        model="m",
        messages=[],
        response="plain text\nsecond line",
    )

    assert "## Response" in md
    assert "plain text\nsecond line" in md


def test_llm_api_skips_logging_when_debug_dir_is_none() -> None:
    api = MistralApi(api_key="test-key", debug_log_dir=None)
    api._log_exchange("complete_chat_async", "m", [], "ok")


@pytest.mark.asyncio
async def test_parse_chat_async_rejects_non_object_json_as_validation_error() -> None:
    api = MistralApi(api_key="test-key", debug_log_dir=None)
    api._client = SimpleNamespace(
        chat=SimpleNamespace(
            complete_async=AsyncMock(
                return_value=SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(content="[]"),
                        ),
                    ],
                ),
            ),
        ),
    )

    with pytest.raises(ValidationError):
        await api.parse_chat_async(
            model_name="m",
            messages=[],
            response_format=_StructuredModel,
        )


def _mistral_error(status_code: int) -> MistralError:
    request = httpx.Request("POST", "https://api.mistral.ai/v1/chat/completions")
    response = httpx.Response(status_code, request=request, text="denied")
    return MistralError("unauthorized", response)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method",
    ["complete_chat_async", "complete_chat_via_thread", "parse_chat_async"],
)
async def test_mistral_on_http_error_reports_status_and_reraises(method: str) -> None:
    error = _mistral_error(401)
    reported: list[tuple[str, str, int]] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    api = MistralApi(api_key="test-key", provider_id="mistral-eu", on_http_error=on_http_error)
    if method == "complete_chat_via_thread":
        api._client = SimpleNamespace(
            chat=SimpleNamespace(complete=Mock(side_effect=error)),
        )
        with pytest.raises(MistralError):
            await api.complete_chat_via_thread("ministral-14b-latest", [])
    elif method == "complete_chat_async":
        api._client = SimpleNamespace(
            chat=SimpleNamespace(complete_async=AsyncMock(side_effect=error)),
        )
        with pytest.raises(MistralError):
            await api.complete_chat_async("ministral-14b-latest", [])
    else:
        api._client = SimpleNamespace(
            chat=SimpleNamespace(complete_async=AsyncMock(side_effect=error)),
        )
        with pytest.raises(MistralError):
            await api.parse_chat_async("ministral-14b-latest", [], _StructuredModel)

    assert reported == [("mistral-eu", "ministral-14b-latest", 401)]
    assert api._provider_id == "mistral-eu"


@pytest.mark.asyncio
async def test_mistral_on_http_error_skips_non_http_failures() -> None:
    reported: list[tuple] = []

    async def on_http_error(provider: str, locator: str, status_code: int) -> None:
        reported.append((provider, locator, status_code))

    api = MistralApi(api_key="test-key", on_http_error=on_http_error)
    assert api._provider_id == "mistral"
    api._client = SimpleNamespace(
        chat=SimpleNamespace(
            complete_async=AsyncMock(
                return_value=SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="not-json"))],
                ),
            ),
        ),
    )
    with pytest.raises(json.JSONDecodeError):
        await api.parse_chat_async("m", [], _StructuredModel)
    assert reported == []

    api._client = SimpleNamespace(
        chat=SimpleNamespace(complete_async=AsyncMock(side_effect=RuntimeError("socket"))),
    )
    with pytest.raises(RuntimeError, match="socket"):
        await api.complete_chat_async("m", [])
    assert reported == []
