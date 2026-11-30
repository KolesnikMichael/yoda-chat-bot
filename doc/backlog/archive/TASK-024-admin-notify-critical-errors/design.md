---
id: TASK-024
doc: design
updated: 2026-11-30
plan_needed: yes
---

# TASK-024: admin notify critical errors — Design

← [[backlog/TASK-024-admin-notify-critical-errors/task|Back to task]] | [[backlog/TASK-024-admin-notify-critical-errors/requirements|Requirements]]

## Solution overview

Introduce a self-contained `yoda/care/` vertical slice (`CareSettings` / `CareState` Data, static `CareCore`, outbound `CarePortal`, and `Care` Integration) wired at startup in `yoda/yoda_chat_bot.py` (`FR-1`, `FR-6`). On main bot startup, `CareCore.parse_settings` validates `settings["care"]` right after `InferenceCatalogCore.resolve_configured` and before external clients or Telegram polling start, while `yoda/mind/evaluation/live_runner.py` stays exempt and leaves all error hooks as `None` (`FR-1`, `FR-6`). Each of the six external HTTP façades (`OpenRouterApi`, `MistralApi`, `EmbeddingsApi`, `CloudflareApi`, `TavilyApi`, `SpeechApi`) accepts an optional `Callable[[str, str, int], Awaitable[None]] | None = None` callback (`FR-2`, `FR-6`), preserving strict `API` layer isolation without importing `Care`, `*Core`, `*Portal`, or `TelegramApi`. When any façade observes an HTTP error status, it invokes the shared `care.notify_http_error(provider, locator, status_code)` hook on the event-loop thread before completing its normal logging/exception/empty-return path (`FR-2`, `FR-5`). `Care` delegates criticality filtering (`{400, 401, 402, 403, 404, 410, 422, 432, 433}`), monotonic `(provider, locator, status_code)` cooldown deduplication, and single-function English plain-text formatting to `CareCore`, then dispatches directly through `CarePortal` → `TelegramApi.send_message(..., parse_mode=None)` without `TYPING` delays while catching and logging any dispatch/Telegram failure at `WARNING` level (`FR-3`, `FR-4`, `FR-5`).

## Architecture

```mermaid
flowchart LR
    subgraph Startup["yoda_chat_bot.py (Integration)"]
        Boot["main()"]
    end

    subgraph APIs["yoda/api/* (API)"]
        OR["OpenRouterApi"]
        MI["MistralApi"]
        EM["EmbeddingsApi"]
        CF["CloudflareApi"]
        TV["TavilyApi"]
        SP["SpeechApi"]
        TG["TelegramApi"]
    end

    subgraph CareSlice["yoda/care/*"]
        C["Care (Integration)"]
        CC["CareCore (Core)"]
        CP["CarePortal (Portal)"]
        CD["CareSettings / CareState (Data)"]
    end

    Boot -->|injects care.notify_http_error| OR & MI & EM & CF & TV & SP
    OR & MI & EM & CF & TV & SP -.->|"await on_http_error(provider, locator, status)"| C
    C -->|pure sync decision + format| CC
    CC -->|reads/updates| CD
    C -->|"await send_alert(text)"| CP
    CP -->|"send_message(..., parse_mode=None)"| TG
```

| Component | Module | IODA | Responsibility |
|-----------|--------|------|----------------|
| `AlertKey`, `CareSettings`, `CareState` | `yoda/care/data.py` | Data | Normalized `care` config DTO and in-memory monotonic cooldown map (`dict[AlertKey, float]`). |
| `CareCore` | `yoda/care/core.py` | Core | Pure static config validation, critical status set check, monotonic cooldown evaluation/update, and single-function English plain-text alert formatting. |
| `CarePortal` | `yoda/care/portal.py` | Portal | Outbound operator adapter sending plain-text alerts to `admin_chat_id` via `TelegramApi` (`parse_mode=None`, no typing action/sleep). |
| `Care` | `yoda/care/care.py` | Integration | Orchestrates `CareCore` + `CarePortal` with injectable `time.monotonic` clock; isolates all exceptions with `logger.warning`. |
| `OpenRouterApi`, `MistralApi`, `EmbeddingsApi`, `CloudflareApi`, `TavilyApi`, `SpeechApi`, `TelegramApi` | `yoda/api/*.py` | API | External HTTP façades reporting `(provider, locator, status_code)` via optional callback and delivering plain-text Telegram messages. |
| `build_chat_backend`, `build_embeddings_api`, `main` | `yoda/api/inference/backends.py`, `yoda/yoda_chat_bot.py` | Integration | Startup validation (`ADR-005`) and shared `care.notify_http_error` injection across all runtime HTTP clients. |

## Key decisions

### Decision 1: Dedicated `yoda/care/` package with plain `Callable` hook on `yoda/api/*`

- **Context:** All six external HTTP façades span chat/vision/summarizer inference, embeddings, web search/extract, image generation, and speech-to-text, while IODA forbids `API` classes from importing `Core`, `Portal`, or `Integration` (`FR-2`, `FR-6`).
- **Options:**
  1. Wrap every caller (`LanguageProvider`, `VisionProvider`, `SummarizerProvider`, `EmbeddingProvider`, `AudioProvider`, `WebSearchTool`, `WebExtractTool`, `TextToImageTool`) in provider/tool-level error interceptors.
  2. Place `Care` under `yoda/care/` (`data.py`, `core.py`, `portal.py`, `care.py`) and inject `Callable[[str, str, int], Awaitable[None]] | None = None` directly into the six `yoda/api/*` façades at `yoda_chat_bot.py` wiring.
- **Choice:** Option 2. `OpenRouterApi`, `EmbeddingsApi`, `TavilyApi`, and `SpeechApi` already normalize or swallow raw HTTP status codes (`ValueError`, `ForbiddenError`, `""`), so observing HTTP status inside the `API` façades avoids leaky exception parsing in higher layers while keeping `yoda/api/*` dependency-free (`ADR candidate: no`).

### Decision 2: Claim cooldown timestamp synchronously before awaiting Telegram delivery

- **Context:** `Mind.process_message_batch` runs perception calls concurrently via `asyncio.gather` (e.g. multi-photo albums or multi-voice batches), and Telegram alert delivery itself can fail (`FR-3`, `FR-5`).
- **Options:**
  1. Record `last_sent_at[key] = now_monotonic` synchronously inside `CareCore.prepare_http_error_alert` before `Care` awaits `CarePortal.send_alert`.
  2. Record `last_sent_at[key]` only after `await CarePortal.send_alert` succeeds.
- **Choice:** Option 1. Because `CareCore.prepare_http_error_alert` runs synchronously before the first `await`, concurrent failures in the same `asyncio.gather` batch deterministically emit one alert instead of racing N duplicate sends, and a broken admin chat (`Forbidden` / `Chat not found`) or degraded Telegram API is throttled to one warning/attempt per cooldown window instead of amplifying every failing provider call (`ADR candidate: no`).

### Decision 3: Observe Tavily HTTP status via `httpx.AsyncClient` response event hook

- **Context:** `AsyncTavilyClient` collapses HTTP `403`, `432`, and `433` into `tavily.errors.ForbiddenError(detail)` without a `.status_code` attribute (`FR-2`, `FR-5`).
- **Options:**
  1. Pass an `httpx.AsyncClient` configured with `event_hooks={"response": [self._on_response]}` into `AsyncTavilyClient(api_key=..., client=...)` (with optional `http_client` constructor injection for `MockTransport` tests).
  2. Bypass `AsyncTavilyClient` and reimplement Tavily REST requests directly in `TavilyApi`.
- **Choice:** Option 1. `AsyncTavilyClient.__init__` natively supports `client: httpx.AsyncClient | None`. An async `response` event hook inspects `response.status_code >= 400` and derives the locator (`"search"` vs `"extract"`) from `response.request.url.path.strip("/")` before `AsyncTavilyClient` raises its native exception (`BadRequestError`, `InvalidAPIKeyError`, `ForbiddenError`, `UsageLimitExceededError`, `httpx.HTTPStatusError`), while network timeouts/connection errors raise before any response hook runs (`ADR candidate: no`).

### Decision 4: Extract `urllib.error.HTTPError.code` in `SpeechApi` sync worker and notify on event loop

- **Context:** `speech_recognition` runs synchronously inside `asyncio.to_thread`; its `obtain_transcription` helper catches `urllib.error.HTTPError as e` and raises `RequestError(f"recognition request failed: {e.reason}")` with `e` attached as `__context__` (`FR-2`, `FR-5`).
- **Options:**
  1. Have `_speech_to_text_sync` return `tuple[str, int | None]`, extracting `HTTPError.code` from direct `HTTPError` or `RequestError.__cause__` / `__context__`, then `await self._on_http_error("google_speech", "speech_to_text", status_code)` in `speech_to_text` after `asyncio.to_thread` returns.
  2. Schedule coroutine callbacks from inside the worker thread via `asyncio.run_coroutine_threadsafe`.
- **Choice:** Option 1. Returning `(text, status_code)` keeps the worker thread pure sync, avoids cross-thread event-loop coupling, ignores `UnknownValueError` and non-HTTP `URLError` failures (`status_code=None`), and preserves `""` return semantics (`ADR candidate: no`).

### Decision 5: Startup ordering in `yoda_chat_bot.py` avoids mutable post-init binding on `Care`

- **Context:** `CarePortal` needs `body.telegram_api` and `body.bot` from `TelegramBot`, while HTTP provider clients need `care.notify_http_error` (`FR-1`, `FR-6`).
- **Options:**
  1. Validate `configured` (`InferenceCatalogCore.resolve_configured`), `care_settings` (`CareCore.parse_settings`), and all required `settings_json` keys upfront, construct `TelegramBot` (which validates `bot_token`/`bot_test_token` without starting polling), construct `CarePortal` + `Care`, and pass `on_http_error=care.notify_http_error` to every HTTP façade.
  2. Construct `Care` in an unbound state and attach `CarePortal` later via a `bind_portal` setter.
- **Choice:** Option 1. `yoda_chat_bot.py` already uses a late-bound `on_post_stop` closure for `TelegramBot`; validating all config keys and constructing `TelegramBot` + `CarePortal` + `Care` before HTTP clients eliminates nullable portal state and ensures missing `care` or `text_to_image` settings fail fast before opening Redis/Chroma (`ADR-005`; `ADR candidate: no`).

## Interfaces

### `yoda/care/data.py` (Data)

```python
from dataclasses import dataclass, field

AlertKey = tuple[str, str, int]  # (provider, locator, status_code)
DEFAULT_CARE_COOLDOWN_SECONDS = 3600


@dataclass(frozen=True)
class CareSettings:
    admin_chat_id: int
    cooldown_seconds: int = DEFAULT_CARE_COOLDOWN_SECONDS


@dataclass
class CareState:
    last_sent_at: dict[AlertKey, float] = field(default_factory=dict)
```

### `yoda/care/core.py` (Core)

```python
CRITICAL_HTTP_STATUS_CODES: frozenset[int] = frozenset(
    {400, 401, 402, 403, 404, 410, 422, 432, 433}
)


class CareCore:
    @staticmethod
    def parse_settings(settings: dict) -> CareSettings: ...

    @staticmethod
    def is_critical_status(status_code: int) -> bool: ...

    @staticmethod
    def should_send_alert(
        last_sent_at: dict[AlertKey, float],
        key: AlertKey,
        *,
        now_monotonic: float,
        cooldown_seconds: int,
    ) -> bool: ...

    @staticmethod
    def format_critical_http_alert(
        provider: str,
        locator: str,
        status_code: int,
    ) -> str:
        return (
            f"Critical provider HTTP {status_code}: "
            f"provider={provider}, target={locator}"
        )

    @staticmethod
    def prepare_http_error_alert(
        state: CareState,
        settings: CareSettings,
        *,
        provider: str,
        locator: str,
        status_code: int,
        now_monotonic: float,
    ) -> str | None: ...
```

**Contract invariants (`CareCore`):**
- `parse_settings`: requires `isinstance(settings.get("care"), dict)` (else `ValueError` naming `care`). `admin_chat_id` rejects `bool`, `float`, `None`, empty/whitespace, non-ASCII/non-decimal strings, and `0`; accepts `int` or stripped signed ASCII decimal `str` (e.g. `"443353331"`, `"-1001234567890"`) normalized to `int` (else `ValueError` naming `care.admin_chat_id`). `cooldown_seconds` defaults to `3600` when absent; rejects `bool`, non-`int` (`float`, `str`, `None`), and `<= 0` with `ValueError` naming `care.cooldown_seconds`.
- `is_critical_status`: returns `True` strictly for `int` (excluding `bool`) in `CRITICAL_HTTP_STATUS_CODES`.
- `should_send_alert`: returns `True` when `key not in last_sent_at` or `(now_monotonic - last_sent_at[key]) >= cooldown_seconds`; pure read (does not mutate `last_sent_at`).
- `prepare_http_error_alert`: returns `None` if `not is_critical_status(status_code)` or `not should_send_alert(...)`; otherwise records `state.last_sent_at[key] = now_monotonic` and returns `format_critical_http_alert(provider, locator, status_code)`.

### `yoda/care/portal.py` (Portal) & `yoda/api/telegram_api.py` (API)

```python
# yoda/api/telegram_api.py
async def send_message(
    self,
    bot,
    chat_id: int,
    message: str,
    reply_to_message_id: int | None = None,
    *,
    parse_mode: str | None = "Markdown",
) -> None: ...


# yoda/care/portal.py
class CarePortal:
    def __init__(self, *, telegram_api: TelegramApi, bot: object, admin_chat_id: int) -> None: ...
    async def send_alert(self, message: str) -> None: ...
```

- `CarePortal.send_alert` calls `await self._telegram_api.send_message(self._bot, chat_id=self._admin_chat_id, message=message, parse_mode=None)` directly without `send_typing_action` or `asyncio.sleep`.
- `TelegramBot.send_message` continues calling `self.telegram_api.send_message(...)` with default `parse_mode="Markdown"` and its existing `3 × 1s` typing loop.

### `yoda/care/care.py` (Integration)

```python
class Care:
    def __init__(
        self,
        *,
        settings: CareSettings,
        portal: CarePortal,
        clock: Callable[[], float] = time.monotonic,
    ) -> None: ...

    async def notify_http_error(
        self,
        provider: str,
        locator: str,
        status_code: int,
    ) -> None: ...
```

- `notify_http_error` wraps `CareCore.prepare_http_error_alert` + `await self._portal.send_alert(message)` in `try / except Exception as exc:` and logs `logger.warning("Failed to dispatch critical provider HTTP alert (provider=%s, locator=%s, status=%s): %s", provider, locator, status_code, exc)` — never propagating exceptions and never logging secrets, response bodies, or user/chat data (`ADR-000`).

### `yoda/api/*` & `yoda/api/inference/backends.py` signatures

All callbacks use `Callable[[str, str, int], Awaitable[None]] | None = None` (`(provider, locator, status_code)`):

| Target | Constructor / factory signature | Reported `(provider, locator)` |
|--------|---------------------------------|--------------------------------|
| `OpenRouterApi` | `__init__(self, api_key: str, base_url: str = _DEFAULT_BASE_URL, *, provider_id: str = "openrouter", on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None)` | `(self._provider_id, model_name)` after `logger.error` on `httpx.HTTPStatusError` |
| `MistralApi` | `__init__(self, api_key: str, debug_log_dir: Path | None = None, *, provider_id: str = "mistral", on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None)` | `(self._provider_id, model_name)` on `MistralError` (`exc.status_code`) across all 3 chat methods |
| `EmbeddingsApi` | `__init__(self, api_key: str, base_url: str = _DEFAULT_BASE_URL, *, provider_id: str = "openrouter", on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None)` | `(self._provider_id, model_name)` after `logger.error` on `httpx.HTTPStatusError` |
| `build_chat_backend` | `build_chat_backend(resolved: ResolvedInference, debug_log_dir: Path | None = None, *, on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None) -> ChatBackend` | Forwards `provider_id=resolved.provider_id` and `on_http_error` |
| `build_embeddings_api` | `build_embeddings_api(resolved: ResolvedInference, *, on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None) -> EmbeddingsApi` | Forwards `provider_id=resolved.provider_id` and `on_http_error` |
| `CloudflareApi` | `__init__(self, account_id: str, api_token: str, *, on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None)` | `("cloudflare", "@cf/black-forest-labs/flux-1-schnell")` on `httpx.HTTPStatusError` (`exc.response.status_code`) |
| `TavilyApi` | `__init__(self, api_key: str, *, on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None, http_client: httpx.AsyncClient | None = None)` | `("tavily", "search" | "extract")` when `response.status_code >= 400` in `httpx` response event hook |
| `SpeechApi` | `__init__(self, *, on_http_error: Callable[[str, str, int], Awaitable[None]] | None = None)` | `("google_speech", "speech_to_text")` when `_speech_to_text_sync` captures `urllib.error.HTTPError.code` |

### Rollout & state notes

- **Persistence:** Deduplication lives exclusively in `CareState.last_sent_at` in process memory and resets on restart (`ADR-000`); zero Redis or ChromaDB schema/data impact.
- **Deployment config:** Production and `--test` deployments require a valid top-level `"care"` block in `settings.json` (`"admin_chat_id"` and optional `"cooldown_seconds"`), or startup aborts with `ValueError` before polling begins.
- **Test-suite invariant:** `tests/test_live_routing_evaluation.py::test_pytest_suite_does_not_import_live_runner_module_at_collection` forbids importing `live_runner` in any other `tests/test_*.py` file; live-eval exemption assertions for `live_runner` MUST stay inside `tests/test_live_routing_evaluation.py`.

## System impact

Canonical artifact inventory (used directly by `create-plan`, `implement-task`, and `review-task`).

| Path / class | IODA | Op | Change | FR |
|--------------|------|----|--------|----|
| `settings.json` | — (config) | edit | Add top-level `"care": {"admin_chat_id": "443353331", "cooldown_seconds": 3600}`. | FR-1 |
| `yoda/care/data.py` / `AlertKey`, `CareSettings`, `CareState` | Data | create | Define `AlertKey`, `DEFAULT_CARE_COOLDOWN_SECONDS`, frozen `CareSettings`, and `CareState`. | FR-1, FR-3 |
| `yoda/care/core.py` / `CareCore` | Core | create | Implement static `parse_settings`, `is_critical_status`, `should_send_alert`, `format_critical_http_alert`, and `prepare_http_error_alert`. | FR-1, FR-2, FR-3, FR-4 |
| `yoda/care/portal.py` / `CarePortal` | Portal | create | Implement outbound plain-text `send_alert` calling `TelegramApi.send_message(..., parse_mode=None)` without typing delays. | FR-4 |
| `yoda/care/care.py` / `Care` | Integration | create | Implement `notify_http_error` orchestrating `CareCore` + `CarePortal` with injectable monotonic clock and `try/except` `logger.warning` isolation. | FR-2, FR-3, FR-4, FR-5, FR-6 |
| `yoda/api/telegram_api.py` / `TelegramApi` | API | edit | Add keyword-only `parse_mode: str | None = "Markdown"` to `send_message`. | FR-4 |
| `yoda/api/openrouter_api.py` / `OpenRouterApi` | API | edit | Add optional `provider_id` and `on_http_error`; await hook on `httpx.HTTPStatusError` after `logger.error` before raising `ValueError`. | FR-2, FR-5, FR-6 |
| `yoda/api/mistral_api.py` / `MistralApi` | API | edit | Add optional `provider_id` and `on_http_error`; catch `MistralError` in `complete_chat_async`, `complete_chat_via_thread`, and `parse_chat_async`, await hook with `exc.status_code`, and re-raise. | FR-2, FR-5, FR-6 |
| `yoda/api/embeddings_api.py` / `EmbeddingsApi` | API | edit | Add optional `provider_id` and `on_http_error`; await hook on `httpx.HTTPStatusError` after `logger.error` before raising `ValueError`. | FR-2, FR-5, FR-6 |
| `yoda/api/inference/backends.py` / `build_chat_backend`, `build_embeddings_api` | Integration | edit | Accept optional `on_http_error` and forward `resolved.provider_id` + `on_http_error` to `OpenRouterApi`, `MistralApi`, and `EmbeddingsApi`. | FR-2, FR-6 |
| `yoda/api/cloudflare_api.py` / `CloudflareApi` | API | edit | Add optional `on_http_error`; catch `httpx.HTTPStatusError`, await hook with `("cloudflare", _MODEL, exc.response.status_code)`, and re-raise. | FR-2, FR-5, FR-6 |
| `yoda/api/tavily_api.py` / `TavilyApi` | API | edit | Add optional `on_http_error` and `http_client`; attach `httpx` async response event hook reporting `("tavily", "search" \| "extract", response.status_code)` on HTTP `>= 400` while preserving Tavily/`httpx` exceptions. | FR-2, FR-5, FR-6 |
| `yoda/api/speech_api.py` / `SpeechApi` | API | edit | Add optional `on_http_error`; capture `urllib.error.HTTPError.code` in `_speech_to_text_sync`, await hook with `("google_speech", "speech_to_text", status_code)` on event-loop thread, and return `""`. | FR-2, FR-5, FR-6 |
| `yoda/yoda_chat_bot.py` / `main` | Integration | edit | Validate `care` and runtime settings before client creation/polling, wire `TelegramBot` → `CarePortal` → `Care`, and inject `care.notify_http_error` into all five catalog clients plus `SpeechApi`, `TavilyApi`, and `CloudflareApi`. | FR-1, FR-6 |
| `tests/test_care.py` | — (test) | create | Cover `CareCore` validation/classification/cooldown/formatting, `CarePortal` + `TelegramApi` `parse_mode=None` vs `TelegramBot.send_message`, `Care` deduplication/concurrency/failure-isolation, `yoda_chat_bot.main` startup validation + shared callback wiring, and `yoda/api/*` import-boundary AST check. | FR-1, FR-2, FR-3, FR-4, FR-5, FR-6 |
| `tests/test_openrouter_api.py` | — (test) | edit | Verify `on_http_error` reporting (`provider_id`, `model_name`, status), non-invocation on network/JSON errors, and preserved `logger.error` + `ValueError`. | FR-2, FR-5, FR-6 |
| `tests/test_mistral_api.py` | — (test) | edit | Verify `on_http_error` reporting on `MistralError` across all 3 chat methods, non-invocation on non-HTTP/JSON errors, and preserved exception re-raise. | FR-2, FR-5, FR-6 |
| `tests/test_embeddings_api.py` | — (test) | edit | Verify `on_http_error` reporting (`provider_id`, `model_name`, status), non-invocation on JSON/shape errors, and preserved `logger.error` + `ValueError`. | FR-2, FR-5, FR-6 |
| `tests/test_inference_catalog.py` | — (test) | edit | Verify `build_chat_backend` / `build_embeddings_api` forward `provider_id` and `on_http_error` (`None` default) and committed `settings.json` passes `CareCore.parse_settings`. | FR-1, FR-2, FR-6 |
| `tests/test_cloudflare_api.py` | — (test) | edit | Verify `on_http_error` reporting on `httpx.HTTPStatusError`, silence on HTTP `200` `success: False`, and preserved exception. | FR-2, FR-5, FR-6 |
| `tests/test_tavily_api.py` | — (test) | create | Verify `TavilyApi.search` and `extract` with `httpx.MockTransport` for `400`, `401`, `403`, `404`, `429`, `432`, `433`, `500`, and timeouts, preserving raised Tavily/`httpx` errors. | FR-2, FR-5, FR-6 |
| `tests/test_speech_api.py` | — (test) | create | Verify `SpeechApi.speech_to_text` captures `HTTPError.code`, ignores `UnknownValueError` and `URLError`, awaits hook on event-loop thread, and returns `""`. | FR-2, FR-5, FR-6 |
| `tests/test_live_routing_evaluation.py` | — (test) | edit | Verify `live_runner` succeeds without `care` in `settings.json` and leaves `on_http_error` unset on constructed chat backend. | FR-1, FR-6 |

Protocol docs (`doc/design/*`): none affected.

## Decisions made (from requirements review)

| Item | Resolution | Affects |
|------|------------|---------|
| `Care` package layout & IODA names | Place `AlertKey`/`CareSettings`/`CareState` (`Data`), `CareCore` (`Core`), `CarePortal` (`Portal`), and `Care` (`Integration`) under `yoda/care/`; add `parse_mode: str \| None = "Markdown"` to `TelegramApi.send_message`. | FR-1, FR-3, FR-4, FR-5, FR-6 |
| Cooldown timestamp recording order | Record `state.last_sent_at[key] = now_monotonic` synchronously in `CareCore.prepare_http_error_alert` before `await CarePortal.send_alert` to prevent duplicate bursts under `asyncio.gather` and avoid Telegram retry storms on broken admin delivery. | FR-3, FR-5 |
| `TavilyApi` HTTP status observation | Inject an `httpx.AsyncClient` response event hook (`event_hooks={"response": [self._on_response]}`) into `AsyncTavilyClient(api_key=..., client=...)`, reading `response.status_code` and `response.request.url.path.strip("/")` before `AsyncTavilyClient` raises statusless `ForbiddenError` on `403`/`432`/`433`. | FR-2, FR-5, FR-6 |

## Open questions

None.
