---
id: TASK-024
doc: requirements
updated: 2026-11-30
---

# TASK-024: admin notify critical errors — Requirements

← [[backlog/TASK-024-admin-notify-critical-errors/task|Back to task]]

## Context

When external HTTP services called by the bot reject requests with non-transient client, credential, configuration, or quota HTTP status codes (`400`, `401`, `402`, `403`, `404`, `410`, `422`, and Tavily's quota/limit codes `432` and `433`), failures currently stop at log files (or silent `""` transcription fallback in `SpeechApi`) while Telegram users receive capability-agnostic safe failures (`ADR-004`). Operators have no proactive visibility when an API key is revoked, credits or plan limits are exhausted, or a configured model/endpoint is retired.

This standalone task introduces fail-fast `settings.json` → `care` validation and an IODA-compliant, in-memory-deduplicated, plain-text Telegram operator alert path across all six external HTTP provider façades (`OpenRouterApi`, `MistralApi`, `EmbeddingsApi`, `CloudflareApi`, `TavilyApi`, `SpeechApi`), while preserving caller error semantics, user-chat capability agnosticism (`ADR-004`), and strict sensitive-data minimization (`ADR-000`).

## Behavioral delta

### Fail-fast startup configuration validation
- **Spec:** `doc/specs/inference-and-operations.md`
- **Operation:** `MODIFIED`

Neither the main bot process nor the live routing evaluation CLI MAY silently fall back to another profile, model, or backend, or silently disable operator notifications, when configuration is missing or invalid:
1. **Main bot process:** MUST validate `inference` and all five consumer `model` references **before** constructing any external model client, and MUST validate remaining required runtime settings (`care.admin_chat_id`, optional `care.cooldown_seconds`, `mind.*` compression/maintenance/summary-store blocks, `tavily_api_key`, `cloudflare_account_id`, `cloudflare_api_token`, and `bot_token` in normal mode or `bot_test_token` in `--test` mode) **before** starting Telegram polling. `care.admin_chat_id` MUST accept a non-zero integer or numeric integer string (normalized to an integer), and `care.cooldown_seconds` MUST default to `3600` seconds when omitted.
2. **Live routing evaluation CLI:** MUST validate `inference` and `agent.model` **before** constructing the chat model client, and MUST validate the evaluation corpus and any requested `--case` ID **before** issuing any live model call, without requiring `care` settings, Telegram tokens, external tool keys, or the other four consumer `model` settings.

Unknown backends, missing required fields, empty `providers`/`profiles`, unknown profile or provider IDs, `base_url` on a `"mistral"` provider, a non-`"openrouter"` embeddings backend, missing or non-object `care`, missing/blank/boolean/non-numeric/zero `care.admin_chat_id`, or boolean/non-integer/non-positive `care.cooldown_seconds` on bot startup MUST raise an immediate error naming the offending configuration key or ID.

#### Scenario: Unknown profile reference aborts startup before network calls
- **GIVEN** `mind.memory.summarizer.model` points to a profile ID absent from `inference.profiles`
- **WHEN** the bot process starts
- **THEN** startup aborts immediately with an error naming the unknown profile ID without falling back to `mind.perception.language.model` or starting Telegram polling

#### Scenario: Non-OpenRouter embeddings profile is rejected at startup
- **GIVEN** `mind.memory.summary_store.embeddings.model` references a profile backed by `"mistral"`
- **WHEN** the bot process starts
- **THEN** startup fails fast with a clear backend mismatch error before initializing clients

#### Scenario: Missing or invalid operator notification settings abort bot startup
- **GIVEN** `settings.json` omits `care.admin_chat_id`, sets a non-numeric or boolean `care.admin_chat_id`, or sets `care.cooldown_seconds` to `0` or a boolean
- **WHEN** the main bot process starts in default or `--test` mode
- **THEN** startup aborts immediately with an error naming the offending `care` setting before starting Telegram polling

### Critical provider HTTP error notifications to operator
- **Spec:** `doc/specs/inference-and-operations.md`
- **Operation:** `ADDED`

When any external HTTP service called by the running bot — conversational/vision/summarizer model inference, summary embeddings, web search or URL extraction, image generation, or speech recognition — responds with a critical client, credential, configuration, or quota HTTP status code (`400`, `401`, `402`, `403`, `404`, `410`, `422`, `432`, or `433`), the system MUST send a concise English plain-text Telegram alert directly to `care.admin_chat_id` without typing-indicator delays or Markdown formatting.

Each operator alert MUST report only the HTTP status code, the external provider identifier (the `inference.providers` entry ID for catalog-backed model and embeddings requests, or the external service identifier for web search/extraction, image generation, and speech recognition), and a non-sensitive target locator (the configured model name or operation identifier). Operator alerts MUST NOT contain credentials, raw HTTP response bodies, user identifiers, user chat identifiers, prompts, search queries, or user message text.

Repeated critical HTTP errors sharing the same `(provider, locator, status_code)` tuple MUST be suppressed in process memory for `care.cooldown_seconds` (default `3600` seconds) after an alert is emitted. Deduplication state MUST reside strictly in process memory (resetting on restart, with nothing written to Redis or the vector store), and an active cooldown on one `(provider, locator, status_code)` tuple MUST NOT suppress alerts when any of the provider, locator, or critical status code differs.

Non-critical HTTP statuses (including `200` responses carrying application-level error payloads, `429`, and `5xx`), network timeouts, connection errors, and local media decoding failures MUST NOT trigger operator alerts. Any failure while delivering an operator alert MUST be logged at warning level and isolated so it never aborts or alters a user turn, scheduled job, or background maintenance pass, while user-facing chat replies remain capability-agnostic without exposing HTTP status codes, provider names, or internal error details. Live routing evaluation CLI runs MUST NOT emit operator alerts.

#### Scenario: Critical HTTP status sends one plain-text privacy-safe alert and suppresses duplicates during cooldown
- **GIVEN** `care.admin_chat_id` and `care.cooldown_seconds` are configured in `settings.json`
- **WHEN** an external provider returns HTTP `401`, `402`, or `432` twice for the same provider and model/operation locator within `care.cooldown_seconds` during user turns or background maintenance
- **THEN** exactly one plain-text Telegram message containing the status code, provider identifier, and locator (and no credentials, response body, or user/chat data) is sent directly to `care.admin_chat_id`, and a subsequent identical failure after `care.cooldown_seconds` elapses sends a new alert

#### Scenario: Distinct locator or status code alerts independently during active cooldown
- **GIVEN** an alert was just sent for a critical HTTP status on one `(provider, locator, status_code)` tuple
- **WHEN** another critical HTTP error occurs within `care.cooldown_seconds` with a different status code, a different operation/model locator, or a different provider
- **THEN** the second critical HTTP error is not suppressed and sends its own plain-text alert to `care.admin_chat_id`

#### Scenario: Non-critical status or failed alert delivery preserves caller and user-chat behavior
- **GIVEN** an external service returns HTTP `429` or `500`, returns HTTP `200` with an application error payload, or returns HTTP `401` while Telegram alert delivery to `care.admin_chat_id` fails
- **WHEN** the bot handles the user turn, scheduled job, or maintenance pass
- **THEN** `429`, `500`, and `200` errors send no operator alert, a failed `401` alert is logged as a warning without crashing the caller, and any user-facing reply remains capability-agnostic without revealing status codes or provider names

## Task requirements

### FR-1: Fail-fast `care` settings validation and live-eval exemption

Validate the top-level `care` configuration block on main bot startup before starting Telegram polling while keeping the live routing evaluation CLI (`yoda/mind/evaluation/live_runner.py`) exempt.

**Acceptance criteria:**
- [ ] Pure `Core` / `Data` validation parses `settings["care"]`, requiring a `dict` with `admin_chat_id` normalized to a non-zero `int` from either an `int` (excluding `bool`) or a stripped signed decimal integer `str` (e.g. `"443353331"` → `443353331`, `"-1001234567890"` → `-1001234567890`).
- [ ] Missing or non-`dict` `care`, or missing, empty/whitespace, `bool`, `float`, non-numeric `str`, or `0` `care.admin_chat_id` raises `ValueError` naming the offending setting (`care` or `care.admin_chat_id`).
- [ ] `care.cooldown_seconds` defaults to `3600` when omitted; when provided, `bool`, `float`, `str`, `None`, or integer `<= 0` raises `ValueError` naming `care.cooldown_seconds`.
- [ ] `yoda/yoda_chat_bot.py` validates `care` before starting Telegram polling in both default and `--test` modes; repo `settings.json` includes `care` with `admin_chat_id` (`"443353331"`) and `cooldown_seconds: 3600`.
- [ ] `yoda/mind/evaluation/live_runner.py` succeeds on a minimal `settings.json` without `care` and never wires or invokes Telegram notifications.

### FR-2: Critical HTTP status detection across all six external provider façades

Observe HTTP error status codes across every external HTTP provider façade in `yoda/api/` and trigger notifications strictly for `{400, 401, 402, 403, 404, 410, 422, 432, 433}`.

**Acceptance criteria:**
- [ ] Pure `Core` logic classifies HTTP status codes `{400, 401, 402, 403, 404, 410, 422, 432, 433}` as critical and rejects all other codes (including `200`, `408`, `409`, `429`, and `5xx`).
- [ ] `OpenRouterApi` (`complete_chat_async`, `parse_chat_async`), `MistralApi` (`complete_chat_async`, `complete_chat_via_thread`, `parse_chat_async` via `MistralError.status_code`), and `EmbeddingsApi` (`embed`) report HTTP status errors with their resolved `provider_id` (defaulting to `"openrouter"` / `"mistral"` when constructed directly) and `model_name` as locator.
- [ ] `CloudflareApi` (`generate_image_bytes`) reports HTTP status errors on non-2xx responses with provider `"cloudflare"` and the model/endpoint locator, and does **not** report HTTP `200` JSON responses where `success` is `False`.
- [ ] `TavilyApi` (`search` and `extract`) preserves and reports the exact HTTP status code (`400`, `401`, `402`, `403`, `404`, `410`, `422`, `432`, `433`) with provider `"tavily"` and operation locator (`"search"` vs `"extract"`), without losing `432` or `433` behind `AsyncTavilyClient`'s statusless `ForbiddenError`.
- [ ] `SpeechApi` (`speech_to_text`) captures `urllib.error.HTTPError.code` from Google speech recognition requests, reports critical codes on the async thread with provider `"google_speech"` and locator `"speech_to_text"`, and does not alert on `UnknownValueError` or non-HTTP `RequestError` failures.
- [ ] Network timeouts, DNS/connection errors, and malformed response payloads across all six façades produce zero operator notifications.

### FR-3: In-memory monotonic cooldown deduplication per `(provider, locator, status_code)`

Suppress duplicate critical alerts for the same `(provider, locator, status_code)` key during `care.cooldown_seconds` without external persistence.

**Acceptance criteria:**
- [ ] Pure `Core` deduplication decision logic evaluates `(provider, locator, status_code)` against monotonic timestamps and `cooldown_seconds` without performing I/O or reading wall-clock globals directly.
- [ ] When an identical `(provider, locator, status_code)` recurs while `elapsed < cooldown_seconds`, no outbound Telegram alert is sent.
- [ ] When `elapsed >= cooldown_seconds`, a recurring `(provider, locator, status_code)` sends a new alert and refreshes the cooldown window for that key.
- [ ] Concurrent or sequential critical failures that differ in `provider` (e.g. `"selectel"` vs `"openrouter"`), `locator` (e.g. `"search"` vs `"extract"` or two models), or `status_code` (e.g. `401` vs `402`) each emit their own alert independently.
- [ ] Deduplication state lives strictly in process memory (`dict`) with zero writes to `StorageApi` (Redis) or `VectorProvider` (ChromaDB).

### FR-4: Privacy-safe, localizable plain-text notice formatting and direct Telegram delivery

Format concise English operator alerts in `Core` and deliver them to `care.admin_chat_id` as plain text without typing-indicator delays.

**Acceptance criteria:**
- [ ] A single static `Core` template function formats the English plain-text notice containing only `status_code`, `provider`, and `locator` so localization requires changing one function.
- [ ] Formatted notices never include API keys/tokens, raw HTTP response bodies, prompts, search queries, URLs, user IDs, user chat IDs, or message text (`ADR-000`), even when locator strings contain characters such as `_`, `/`, `:`, or `@`.
- [ ] Outbound admin delivery sends via `TelegramApi` to `care.admin_chat_id` with `parse_mode=None` (no Markdown parsing) and without the `3 × 1s` `TYPING` sleep/action loop used by `TelegramBot.send_message`, while user-chat `TelegramBot.send_message` keeps its existing `TYPING` + `parse_mode="Markdown"` behavior.

### FR-5: Notification failure isolation and unchanged caller / user-chat semantics

Ensure operator notification errors never disrupt callers and provider/user-facing error handling stays intact.

**Acceptance criteria:**
- [ ] Any exception raised during alert dispatch or Telegram delivery is caught inside the `Care` integration/portal boundary and logged via `logger.warning` without propagating to the calling façade, tool, `Mind`, `JobDispatcher`, or `Maintenance`.
- [ ] All six `yoda/api/*` façades preserve their existing caller contracts and log statements whether an alert is sent, suppressed by cooldown, or fails during Telegram delivery (`OpenRouterApi` and `EmbeddingsApi` still log `logger.error` and raise `ValueError`; `CloudflareApi` still raises `httpx.HTTPStatusError`; `MistralApi` still raises the original `MistralError`; `TavilyApi` still raises the original Tavily/`httpx` error; `SpeechApi` still returns `""`).
- [ ] User-facing replies on failed turns remain capability-agnostic (`ADR-004`), containing no HTTP status codes, provider names, or response bodies.

### FR-6: Shared runtime wiring across all consumers with optional `API` hook boundary

Wire one shared `Care` notifier into every external HTTP provider client in `yoda/yoda_chat_bot.py` while keeping `yoda/api/*` decoupled from higher IODA layers.

**Acceptance criteria:**
- [ ] All six `yoda/api/*` façades plus `build_chat_backend` and `build_embeddings_api` accept an optional async error callback defaulting to `None`, and no module under `yoda/api/` imports `Care`, `*Core` outside `yoda/api/inference/`, `*Portal`, or `TelegramApi`.
- [ ] `yoda/yoda_chat_bot.py` injects the shared `Care` callback into all five resolved inference/embeddings clients (`language`, `agent`, `vision`, `summarizer`, `embeddings`) as well as `SpeechApi`, `TavilyApi`, and `CloudflareApi`, so repeated failures on a shared `(provider, locator, status_code)` across different consumers (e.g. `language`, `agent`, and `summarizer` sharing one profile) deduplicate through one cooldown table.
- [ ] Existing unit tests that instantiate `OpenRouterApi`, `MistralApi`, `EmbeddingsApi`, `CloudflareApi`, `TavilyApi`, or `SpeechApi` without the callback continue to pass unchanged.

## Constraints & assumptions

- **Constraint (IODA):** `CareCore` must be pure, sync, and static (depending only on `Data`); outbound Telegram adaptation belongs in a `*Portal` / `TelegramApi` method; orchestration and callback binding belong in an `Integration` (`Care` + `yoda_chat_bot.py`); `yoda/api/*` façades may only accept a plain `Callable[..., Awaitable[None]] | None` hook.
- **Constraint (`ADR-000` & `ADR-004`):** Admin alerts and `WARNING`/`ERROR` logs must never include user message replicas, user/chat IDs, prompts, or credentials, and user chats must remain capability-agnostic.
- **Constraint (Startup ordering, `ADR-005`):** `InferenceCatalogCore.resolve_configured` continues to run before model clients are constructed, and `care` validation runs before Telegram polling starts.
- **Assumption (`observable: no`):** All six `yoda/api/*` façades and `build_chat_backend` / `build_embeddings_api` default their optional async HTTP-error hook to `None` so unit tests and `live_runner.py` remain isolated without passing dummy callbacks.
- **Assumption (`observable: no`):** `build_chat_backend` and `build_embeddings_api` forward `ResolvedInference.provider_id` to `OpenRouterApi`, `MistralApi`, and `EmbeddingsApi` (defaulting to `"openrouter"` / `"mistral"` on direct construction), while fixed-service façades pass `"cloudflare"`, `"tavily"`, and `"google_speech"` with model or operation locators (`model_name`, `"@cf/black-forest-labs/flux-1-schnell"`, `"search"`, `"extract"`, `"speech_to_text"`).
- **Assumption (`observable: no`):** `SpeechApi.speech_to_text` captures `urllib.error.HTTPError.code` inside its sync worker thread and awaits the async error hook on the event-loop thread after `asyncio.to_thread` completes, avoiding cross-thread event-loop calls while preserving `""` return semantics.

## Out of scope

- Alerting on HTTP `200` responses containing provider-level error envelopes (e.g. Cloudflare `{"success": false, ...}`).
- Alerting or retrying on transient/rate-limit/server HTTP statuses (`429`, `5xx`), network timeouts, DNS/connection errors, Redis failures, ChromaDB failures, or local filesystem/audio-decoding errors.
- Persisting alert cooldown/deduplication state across restarts in Redis.
- Adding top-level `try/except` recovery around `Mind._handle_agent_task` or `_reply_and_send` (tracked separately in `doc/backlog/main.md`).
- Sending operator alerts during `yoda/mind/evaluation/live_runner.py` runs.
