import ast
import asyncio
import json
import logging
import sys
from pathlib import Path

import pytest

from yoda.api.telegram_api import TelegramApi
from yoda.care.care import Care
from yoda.care.core import CareCore
from yoda.care.data import CareSettings, CareState
from yoda.care.portal import CarePortal
from yoda.embodiment.telegram_bot import TelegramBot


def test_parse_settings_normalizes_admin_chat_id_and_defaults_cooldown() -> None:
    settings = CareCore.parse_settings({"care": {"admin_chat_id": "443353331"}})
    assert settings == CareSettings(admin_chat_id=443353331, cooldown_seconds=3600)

    negative = CareCore.parse_settings(
        {"care": {"admin_chat_id": "  -1001234567890  ", "cooldown_seconds": 60}}
    )
    assert negative == CareSettings(admin_chat_id=-1001234567890, cooldown_seconds=60)

    integer = CareCore.parse_settings(
        {"care": {"admin_chat_id": 443353331, "cooldown_seconds": 1}}
    )
    assert integer.admin_chat_id == 443353331
    assert integer.cooldown_seconds == 1


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"care": None},
        {"care": ["443353331"]},
        {"care": "443353331"},
        {"care": 443353331},
    ],
)
def test_parse_settings_rejects_missing_or_non_dict_care(payload: dict) -> None:
    with pytest.raises(ValueError, match=r"^Invalid care$"):
        CareCore.parse_settings(payload)


@pytest.mark.parametrize(
    "admin_chat_id",
    ["", "   ", True, False, 1.5, "abc", "12a", "443 331", 0, "0", "-0", None, ["1"]],
)
def test_parse_settings_rejects_invalid_admin_chat_id(admin_chat_id: object) -> None:
    with pytest.raises(ValueError, match=r"care\.admin_chat_id"):
        CareCore.parse_settings({"care": {"admin_chat_id": admin_chat_id}})


def test_parse_settings_rejects_missing_admin_chat_id() -> None:
    with pytest.raises(ValueError, match=r"care\.admin_chat_id"):
        CareCore.parse_settings({"care": {}})


@pytest.mark.parametrize("cooldown", [True, False, 1.5, "3600", None, 0, -1])
def test_parse_settings_rejects_invalid_cooldown(cooldown: object) -> None:
    with pytest.raises(ValueError, match=r"care\.cooldown_seconds"):
        CareCore.parse_settings(
            {"care": {"admin_chat_id": 443353331, "cooldown_seconds": cooldown}}
        )


@pytest.mark.parametrize("status_code", [400, 401, 402, 403, 404, 410, 422, 432, 433])
def test_is_critical_status_accepts_critical_codes(status_code: int) -> None:
    assert CareCore.is_critical_status(status_code) is True


@pytest.mark.parametrize("status_code", [200, 201, 408, 409, 429, 500, 503, True, False])
def test_is_critical_status_rejects_other_codes(status_code: object) -> None:
    assert CareCore.is_critical_status(status_code) is False  # type: ignore[arg-type]


def test_should_send_alert_reads_cooldown_without_mutating() -> None:
    key = ("openrouter", "qwen/model", 401)
    last_sent_at = {key: 10.0}
    snapshot = dict(last_sent_at)

    assert CareCore.should_send_alert(
        last_sent_at, key, now_monotonic=10.0 + 3599, cooldown_seconds=3600,
    ) is False
    assert CareCore.should_send_alert(
        last_sent_at, key, now_monotonic=10.0 + 3600, cooldown_seconds=3600,
    ) is True
    assert CareCore.should_send_alert(
        last_sent_at, ("openrouter", "other", 401), now_monotonic=10.0, cooldown_seconds=3600,
    ) is True
    assert last_sent_at == snapshot


def test_prepare_http_error_alert_records_timestamp_and_formats_plain_text() -> None:
    state = CareState()
    settings = CareSettings(admin_chat_id=443353331, cooldown_seconds=3600)
    locator = "provider/model_name:tag@rev"

    message = CareCore.prepare_http_error_alert(
        state,
        settings,
        provider="selectel",
        locator=locator,
        status_code=402,
        now_monotonic=50.0,
    )

    assert message == (
        "Critical provider HTTP 402: "
        f"provider=selectel, target={locator}"
    )
    assert state.last_sent_at[("selectel", locator, 402)] == 50.0
    assert "sk-" not in message
    assert "user" not in message.lower()

    suppressed = CareCore.prepare_http_error_alert(
        state,
        settings,
        provider="selectel",
        locator=locator,
        status_code=402,
        now_monotonic=50.0 + 3599,
    )
    assert suppressed is None
    assert state.last_sent_at[("selectel", locator, 402)] == 50.0

    refreshed = CareCore.prepare_http_error_alert(
        state,
        settings,
        provider="selectel",
        locator=locator,
        status_code=401,
        now_monotonic=60.0,
    )
    assert refreshed is not None
    assert state.last_sent_at[("selectel", locator, 401)] == 60.0

    non_critical = CareCore.prepare_http_error_alert(
        state,
        settings,
        provider="selectel",
        locator=locator,
        status_code=429,
        now_monotonic=70.0,
    )
    assert non_critical is None
    assert ("selectel", locator, 429) not in state.last_sent_at


class _RecordingBot:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_message(self, **kwargs: object) -> None:
        self.sent.append(kwargs)


class _FakeTelegramApi:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def send_typing_action(self, bot: object, chat_id: int) -> None:
        self.calls.append(("typing", chat_id))

    async def send_message(
        self,
        bot: object,
        chat_id: int,
        message: str,
        reply_to_message_id: int | None = None,
        *,
        parse_mode: str | None = "Markdown",
    ) -> None:
        self.calls.append(("message", bot, chat_id, message, reply_to_message_id, parse_mode))


@pytest.mark.asyncio
async def test_send_alert_uses_plain_parse_mode_without_typing() -> None:
    bot = object()
    api = _FakeTelegramApi()
    portal = CarePortal(telegram_api=api, bot=bot, admin_chat_id=-1001234567890)  # type: ignore[arg-type]

    await portal.send_alert("Critical provider HTTP 401: provider=tavily, target=search")

    assert api.calls == [
        (
            "message",
            bot,
            -1001234567890,
            "Critical provider HTTP 401: provider=tavily, target=search",
            None,
            None,
        )
    ]


@pytest.mark.asyncio
async def test_telegram_api_parse_mode_defaults_to_markdown() -> None:
    bot = _RecordingBot()
    api = TelegramApi()
    await api.send_message(bot, chat_id=7, message="hello")
    assert bot.sent[0]["parse_mode"] == "Markdown"


@pytest.mark.asyncio
async def test_telegram_bot_send_message_keeps_markdown_and_typing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    monkeypatch.setattr("yoda.embodiment.telegram_bot.asyncio.sleep", fake_sleep)

    class RecordingApi:
        def __init__(self) -> None:
            self.application = type("App", (), {"bot": object()})()
            self.typing: list[int] = []
            self.messages: list[dict] = []

        def build_application(self, token: str, post_stop: object = None) -> object:
            return self.application

        def register_handlers(self, **kwargs: object) -> None:
            return None

        async def send_typing_action(self, bot: object, chat_id: int) -> None:
            self.typing.append(chat_id)

        async def send_message(
            self,
            bot: object,
            chat_id: int,
            message: str,
            reply_to_message_id: int | None = None,
            *,
            parse_mode: str | None = "Markdown",
        ) -> None:
            self.messages.append(
                {
                    "chat_id": chat_id,
                    "message": message,
                    "reply_to_message_id": reply_to_message_id,
                    "parse_mode": parse_mode,
                }
            )

    api = RecordingApi()
    bot = TelegramBot({"bot_token": "123:ABC"}, telegram_api=api)  # type: ignore[arg-type]
    await bot.send_message(42, "hello _user_")

    assert sleeps == [1, 1, 1]
    assert api.typing == [42, 42, 42]
    assert api.messages == [
        {
            "chat_id": 42,
            "message": "hello _user_",
            "reply_to_message_id": None,
            "parse_mode": "Markdown",
        }
    ]


def _care(clock: dict[str, float], sent: list[str], *, fail: bool = False) -> Care:
    settings = CareSettings(admin_chat_id=443353331, cooldown_seconds=3600)

    class _Portal:
        async def send_alert(self, message: str) -> None:
            if fail:
                raise RuntimeError("admin chat unavailable")
            await asyncio.sleep(0)
            sent.append(message)

    return Care(settings=settings, portal=_Portal(), clock=lambda: clock["now"])  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_notify_http_error_suppresses_inside_cooldown_and_refreshes_after() -> None:
    clock = {"now": 100.0}
    sent: list[str] = []
    care = _care(clock, sent)

    await care.notify_http_error("openrouter", "qwen/model", 401)
    clock["now"] = 100.0 + 3599
    await care.notify_http_error("openrouter", "qwen/model", 401)
    clock["now"] = 100.0 + 3600
    await care.notify_http_error("openrouter", "qwen/model", 401)

    assert sent == [
        "Critical provider HTTP 401: provider=openrouter, target=qwen/model",
        "Critical provider HTTP 401: provider=openrouter, target=qwen/model",
    ]


@pytest.mark.asyncio
async def test_notify_http_error_alerts_independent_keys() -> None:
    clock = {"now": 0.0}
    sent: list[str] = []
    care = _care(clock, sent)

    await care.notify_http_error("openrouter", "model-a", 401)
    await care.notify_http_error("selectel", "model-a", 401)
    await care.notify_http_error("openrouter", "model-b", 401)
    await care.notify_http_error("openrouter", "model-a", 402)
    await care.notify_http_error("tavily", "search", 432)
    await care.notify_http_error("tavily", "extract", 432)

    assert len(sent) == 6


@pytest.mark.asyncio
async def test_notify_http_error_concurrent_same_key_sends_once() -> None:
    clock = {"now": 5.0}
    sent: list[str] = []
    care = _care(clock, sent)

    await asyncio.gather(
        care.notify_http_error("cloudflare", "@cf/black-forest-labs/flux-1-schnell", 403),
        care.notify_http_error("cloudflare", "@cf/black-forest-labs/flux-1-schnell", 403),
    )

    assert sent == [
        "Critical provider HTTP 403: "
        "provider=cloudflare, target=@cf/black-forest-labs/flux-1-schnell"
    ]


@pytest.mark.asyncio
async def test_notify_http_error_failed_send_stays_inside_cooldown(
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = {"now": 8.0}
    sent: list[str] = []
    care = _care(clock, sent, fail=True)

    with caplog.at_level(logging.WARNING, logger="yoda.care.care"):
        await care.notify_http_error("google_speech", "speech_to_text", 401)
        await care.notify_http_error("google_speech", "speech_to_text", 401)

    assert sent == []
    warnings = [record.message for record in caplog.records]
    assert len(warnings) == 1
    assert "provider=google_speech" in warnings[0]
    assert "locator=speech_to_text" in warnings[0]
    assert "status=401" in warnings[0]
    assert "admin chat unavailable" in warnings[0]


@pytest.mark.asyncio
async def test_notify_http_error_ignores_non_critical_status() -> None:
    clock = {"now": 1.0}
    sent: list[str] = []
    care = _care(clock, sent)
    await care.notify_http_error("openrouter", "model", 429)
    await care.notify_http_error("openrouter", "model", 500)
    await care.notify_http_error("cloudflare", "@cf/black-forest-labs/flux-1-schnell", 200)
    assert sent == []


def test_prepare_http_error_alert_state_is_process_memory_only() -> None:
    root = Path(__file__).resolve().parents[1] / "yoda" / "care"
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        modules: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.append(node.module)
        for module in modules:
            assert "redis" not in module
            assert "chromadb" not in module
            assert "storage_api" not in module


def test_api_import_boundary_excludes_care_portal_and_foreign_core() -> None:
    root = Path(__file__).resolve().parents[1] / "yoda" / "api"
    violations: list[str] = []
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            imported: list[tuple[str, str | None]] = []
            if isinstance(node, ast.Import):
                imported.extend((alias.name, None) for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                imported.extend((module, alias.name) for alias in node.names)
            for module, name in imported:
                if module.startswith("yoda.care") or name == "Care":
                    violations.append(f"{path}: {module} {name}")
                if name is not None and name.endswith("Portal"):
                    violations.append(f"{path}: {module} {name}")
                if name == "TelegramApi" or module.endswith("telegram_api"):
                    violations.append(f"{path}: {module} {name}")
                if (
                    name is not None
                    and name.endswith("Core")
                    and not module.startswith("yoda.api.inference")
                ):
                    violations.append(f"{path}: {module} {name}")
    assert violations == []


def _load_repo_settings() -> dict:
    settings_path = Path(__file__).resolve().parents[1] / "settings.json"
    return json.loads(settings_path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("test_mode", [False, True])
@pytest.mark.parametrize(
    ("care", "match"),
    [
        (None, r"^Invalid care$"),
        ({"admin_chat_id": True}, r"care\.admin_chat_id"),
        ({"admin_chat_id": ""}, r"care\.admin_chat_id"),
        ({"admin_chat_id": "443353331", "cooldown_seconds": 0}, r"care\.cooldown_seconds"),
        ({"admin_chat_id": "443353331", "cooldown_seconds": True}, r"care\.cooldown_seconds"),
    ],
)
def test_main_rejects_invalid_care_before_polling(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    test_mode: bool,
    care: object,
    match: str,
) -> None:
    import yoda.yoda_chat_bot as bot_module

    settings = _load_repo_settings()
    if care is None:
        settings.pop("care", None)
    else:
        settings["care"] = care
    (tmp_path / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    argv = ["yoda", "--test"] if test_mode else ["yoda"]
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setattr(bot_module.logging, "basicConfig", lambda **kwargs: None)

    def _storage_constructed(*args: object, **kwargs: object) -> None:
        raise AssertionError("storage constructed")

    def _polling_started(*args: object, **kwargs: object) -> None:
        raise AssertionError("polling started")

    monkeypatch.setattr(bot_module, "StorageApi", _storage_constructed)
    monkeypatch.setattr(bot_module.TelegramBot, "wake_up", _polling_started)

    with pytest.raises(ValueError, match=match):
        bot_module.main()


def test_main_wires_one_shared_http_error_callback(monkeypatch: pytest.MonkeyPatch) -> None:
    import yoda.yoda_chat_bot as bot_module
    from yoda.api.cloudflare_api import CloudflareApi
    from yoda.api.embeddings_api import EmbeddingsApi
    from yoda.api.openrouter_api import OpenRouterApi
    from yoda.api.speech_api import SpeechApi
    from yoda.api.tavily_api import TavilyApi
    from yoda.care.care import Care

    monkeypatch.setattr(sys, "argv", ["yoda", "--test"])
    monkeypatch.setattr(bot_module.logging, "basicConfig", lambda **kwargs: None)

    class _Dummy:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

    monkeypatch.setattr(bot_module, "VectorProvider", _Dummy)
    monkeypatch.setattr(bot_module.TelegramBot, "wake_up", lambda self, mind, on_start=None: None)

    captured: list[object] = []

    def _wrap(cls: type) -> object:
        original = cls.__init__

        def wrapped(self: object, *args: object, **kwargs: object) -> None:
            original(self, *args, **kwargs)
            captured.append(self._on_http_error)  # type: ignore[attr-defined]

        return wrapped

    for cls in (OpenRouterApi, EmbeddingsApi, SpeechApi, TavilyApi, CloudflareApi):
        monkeypatch.setattr(cls, "__init__", _wrap(cls))

    bot_module.main()

    assert len(captured) == 8
    assert captured[0] is not None
    assert all(hook is captured[0] for hook in captured)
    assert captured[0].__func__ is Care.notify_http_error  # type: ignore[attr-defined]
