---
id: TASK-024
doc: plan
updated: 2026-11-30
last_step: 5.2 
branch: feat/TASK-024-admin-notify-critical-errors
---

# TASK-024: admin notify critical errors — Implementation plan

← [[backlog/TASK-024-admin-notify-critical-errors/task|Back to task]] | [[backlog/TASK-024-admin-notify-critical-errors/requirements|Requirements]] | [[backlog/TASK-024-admin-notify-critical-errors/design|Design]]

## Context to load

- [[backlog/TASK-024-admin-notify-critical-errors/requirements|requirements]] — Behavioral delta and FR-1…FR-6
- [[backlog/TASK-024-admin-notify-critical-errors/design|design]] — «Interfaces», «Key decisions», and «System impact» (canonical file inventory)
- AGENTS.md (IODA + coding guidelines), coding_behavior.md
- [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]], [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]], [[design/decisions/ADR-005-inference-catalog-resolves-before-clients|ADR-005]]
- `yoda/care/data.py`, `yoda/care/core.py`, `yoda/care/portal.py`, `yoda/care/care.py` (create)
- `yoda/api/telegram_api.py`, `yoda/api/openrouter_api.py`, `yoda/api/mistral_api.py`, `yoda/api/embeddings_api.py`, `yoda/api/inference/backends.py`, `yoda/api/cloudflare_api.py`, `yoda/api/tavily_api.py`, `yoda/api/speech_api.py`
- `yoda/yoda_chat_bot.py`, `yoda/embodiment/telegram_bot.py` (`send_message` stays typing + default Markdown), `yoda/mind/evaluation/live_runner.py` (read-only; hook stays default `None`)
- `settings.json`
- `tests/test_care.py` (create), `tests/test_openrouter_api.py`, `tests/test_mistral_api.py`, `tests/test_embeddings_api.py`, `tests/test_inference_catalog.py`, `tests/test_cloudflare_api.py`, `tests/test_tavily_api.py` (create), `tests/test_speech_api.py` (create), `tests/test_live_routing_evaluation.py`

## Pre-flight

- [x] Working tree has no unrelated edits (`git status`; task `*.md` docs are allowed)
- [x] On feature branch `feat/TASK-024-admin-notify-critical-errors` (create from `main` on first start)
- [x] Baseline tests green: `.venv/bin/python -m pytest`
- [x] `tests/test_live_routing_evaluation.py::test_pytest_suite_does_not_import_live_runner_module_at_collection` stays the only place that imports `live_runner`

## Stages

### Stage 1: Care data and core

**Goal:** Pure `care` config, critical-status, cooldown, and plain-text formatting decisions are green with no I/O.

- [x] **1.1** Care data and `CareCore`
  - Files: `yoda/care/data.py`, `yoda/care/core.py`, `tests/test_care.py`
  - Action: Add Data `AlertKey`, `CareSettings`, and `CareState`, plus static Core `parse_settings`, `is_critical_status`, `should_send_alert`, `format_critical_http_alert`, and `prepare_http_error_alert` per [[backlog/TASK-024-admin-notify-critical-errors/design#Interfaces|Interfaces]]. Import `yoda.care.data` / `yoda.care.core` directly and do not add `yoda/care/__init__.py`. TDD covers normalization and fail-fast of `care` / `care.admin_chat_id` / `care.cooldown_seconds`, the critical status set, distinct-key cooldown reads, and synchronous `last_sent_at` recording inside `prepare_http_error_alert` ([[backlog/TASK-024-admin-notify-critical-errors/design#Decision 2: Claim cooldown timestamp synchronously before awaiting Telegram delivery|Decision 2]]).
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_care.py -k "parse_settings or is_critical_status or should_send_alert or prepare_http_error_alert"`
  - Commit: `feat(TASK-024): 1.1 care data and core`

**Checkpoint Stage 1:** `.venv/bin/python -m pytest`

### Stage 2: Plain-text portal and Care integration

**Goal:** Operator delivery is plain text, and `Care.notify_http_error` dedups and swallows dispatch failures.

- [x] **2.1** `parse_mode` and `CarePortal`
  - Files: `yoda/api/telegram_api.py`, `yoda/care/portal.py`, `tests/test_care.py`
  - Action: Add keyword-only `parse_mode: str | None = "Markdown"` on API `TelegramApi.send_message`, and add Portal `CarePortal.send_alert` that calls it with `parse_mode=None` and no typing sleep ([[backlog/TASK-024-admin-notify-critical-errors/design#Interfaces|Interfaces]], [[backlog/TASK-024-admin-notify-critical-errors/design#Decision 1: Dedicated `yoda/care/` package with plain `Callable` hook on `yoda/api/*`|Decision 1]]). TDD asserts that path and that `TelegramBot.send_message` still uses the default Markdown parse mode plus its typing loop.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_care.py -k "send_alert or parse_mode"`
  - Commit: `feat(TASK-024): 2.1 plain-text care portal`

- [x] **2.2** `Care.notify_http_error`
  - Files: `yoda/care/care.py`, `tests/test_care.py`
  - Action: Add Integration `Care` with an injectable monotonic clock. `notify_http_error` calls `CareCore.prepare_http_error_alert` and, only when it returns text, awaits `CarePortal.send_alert`, inside `try/except` that logs `logger.warning` and does not propagate ([[backlog/TASK-024-admin-notify-critical-errors/design#Interfaces|Interfaces]], [[backlog/TASK-024-admin-notify-critical-errors/design#Decision 2: Claim cooldown timestamp synchronously before awaiting Telegram delivery|Decision 2]]). TDD covers suppression inside the cooldown window, a fresh alert after the window, independent keys, one send when the same key is gathered concurrently, and a failed send that stays inside the cooldown.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_care.py -k "notify_http_error"`
  - Commit: `feat(TASK-024): 2.2 care notify isolation`

**Checkpoint Stage 2:** `.venv/bin/python -m pytest`

### Stage 3: Catalog HTTP façades

**Goal:** OpenRouter, Mistral, and embeddings report `(provider_id, model_name, status)` through an optional hook and keep today's exceptions.

- [x] **3.1** OpenRouter and embeddings hooks
  - Files: `yoda/api/openrouter_api.py`, `yoda/api/embeddings_api.py`, `tests/test_openrouter_api.py`, `tests/test_embeddings_api.py`
  - Action: Add optional `provider_id` and `on_http_error` (`None` by default) on both API classes. On `httpx.HTTPStatusError`, await the hook with `(provider_id, model_name, status)` after the existing `logger.error` and before the existing `ValueError`; do not call it for timeouts, connection errors, or malformed JSON/shape failures ([[backlog/TASK-024-admin-notify-critical-errors/design#Interfaces|Interfaces]]).
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_openrouter_api.py tests/test_embeddings_api.py -k "on_http_error or http_error"`
  - Commit: `feat(TASK-024): 3.1 openrouter and embeddings http hooks`

- [x] **3.2** Mistral hook
  - Files: `yoda/api/mistral_api.py`, `tests/test_mistral_api.py`
  - Action: Add optional `provider_id` (`"mistral"`) and `on_http_error` on API `MistralApi`. In `complete_chat_async`, `complete_chat_via_thread`, and `parse_chat_async`, await the hook with `MistralError.status_code` and re-raise the original error; skip the hook when the failure is not an HTTP `MistralError` ([[backlog/TASK-024-admin-notify-critical-errors/design#Interfaces|Interfaces]]).
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_mistral_api.py -k "on_http_error"`
  - Commit: `feat(TASK-024): 3.2 mistral http hook`

- [x] **3.3** Backend factories
  - Files: `yoda/api/inference/backends.py`, `tests/test_inference_catalog.py`
  - Action: Integration `build_chat_backend` and `build_embeddings_api` accept optional `on_http_error` defaulting to `None` and forward `resolved.provider_id` plus that hook to `OpenRouterApi`, `MistralApi`, and `EmbeddingsApi` ([[backlog/TASK-024-admin-notify-critical-errors/design#Interfaces|Interfaces]]). Existing direct constructors stay valid without the new arguments.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_inference_catalog.py -k "build_chat_backend or build_embeddings_api"`
  - Commit: `feat(TASK-024): 3.3 forward provider id and http hook`

**Checkpoint Stage 3:** `.venv/bin/python -m pytest`

### Stage 4: Fixed-service HTTP façades

**Goal:** Cloudflare, Tavily, and speech report critical HTTP statuses and keep their current caller results.

- [x] **4.1** Cloudflare hook
  - Files: `yoda/api/cloudflare_api.py`, `tests/test_cloudflare_api.py`
  - Action: Add optional `on_http_error` on API `CloudflareApi`. Catch `httpx.HTTPStatusError`, await `("cloudflare", "@cf/black-forest-labs/flux-1-schnell", status)`, and re-raise. HTTP 200 bodies with `success: false` still raise `ValueError` and do not call the hook ([[backlog/TASK-024-admin-notify-critical-errors/design#Interfaces|Interfaces]]).
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_cloudflare_api.py -k "on_http_error or http_status or success"`
  - Commit: `feat(TASK-024): 4.1 cloudflare http hook`

- [x] **4.2** Tavily status hook
  - Files: `yoda/api/tavily_api.py`, `tests/test_tavily_api.py`
  - Action: Add optional `on_http_error` and `http_client` on API `TavilyApi`. Pass an `httpx.AsyncClient` response event hook into `AsyncTavilyClient` so `status >= 400` reports `("tavily", "search"|"extract", status)` from the request path before the client raises, including `432` and `433` ([[backlog/TASK-024-admin-notify-critical-errors/design#Decision 3: Observe Tavily HTTP status via `httpx.AsyncClient` response event hook|Decision 3]]). TDD uses `httpx.MockTransport` for `400`, `401`, `403`, `404`, `429`, `432`, `433`, `500`, and timeouts, and asserts the original Tavily or `httpx` error still propagates. Timeouts and connection errors do not call the hook.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_tavily_api.py -k "on_http_error or http_status"`
  - Commit: `feat(TASK-024): 4.2 tavily http status hook`

- [x] **4.3** Speech status hook
  - Files: `yoda/api/speech_api.py`, `tests/test_speech_api.py`
  - Action: Add optional `on_http_error` on API `SpeechApi`. `_speech_to_text_sync` returns `(text, status_code)`, extracting `urllib.error.HTTPError.code` from a direct `HTTPError` or `RequestError.__cause__` / `__context__`; `speech_to_text` awaits `("google_speech", "speech_to_text", status_code)` on the event-loop thread and still returns `""` ([[backlog/TASK-024-admin-notify-critical-errors/design#Decision 4: Extract `urllib.error.HTTPError.code` in `SpeechApi` sync worker and notify on event loop|Decision 4]]). `UnknownValueError` and non-HTTP `URLError` leave `status_code` unset and do not call the hook.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_speech_api.py -k "on_http_error or speech_to_text"`
  - Commit: `feat(TASK-024): 4.3 speech http hook`

**Checkpoint Stage 4:** `.venv/bin/python -m pytest`

### Stage 5: Startup wiring

**Goal:** One shared `Care` callback is injected for the main bot, and live eval stays exempt.

- [x] **5.1** Settings, `main` wiring, and API import boundary
  - Files: `settings.json`, `yoda/yoda_chat_bot.py`, `tests/test_care.py`, `tests/test_inference_catalog.py`
  - Action: Add top-level `"care": {"admin_chat_id": "443353331", "cooldown_seconds": 3600}` to `settings.json`. In Integration `main`, run `InferenceCatalogCore.resolve_configured`, `CareCore.parse_settings`, and the existing required-key reads (including `text_to_image`) before Redis or Chroma, then construct `TelegramBot`, `CarePortal`, and `Care` before the HTTP clients and pass `care.notify_http_error` into all five catalog builders plus `SpeechApi`, `TavilyApi`, and `CloudflareApi` ([[backlog/TASK-024-admin-notify-critical-errors/design#Decision 5: Startup ordering in `yoda_chat_bot.py` avoids mutable post-init binding on `Care`|Decision 5]]). TDD asserts fail-fast `ValueError` names for invalid `care` in default and `--test` modes, one shared callback across those clients, `CareCore.parse_settings` on the committed file, and an AST check that no `yoda/api/` module imports `Care`, a `*Portal`, `TelegramApi`, or a `*Core` defined outside `yoda/api/inference/`.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_care.py tests/test_inference_catalog.py -k "main or care or import_boundary or repo_settings"`
  - Commit: `feat(TASK-024): 5.1 wire care at startup`

- [x] **5.2** Live-eval exemption
  - Files: `tests/test_live_routing_evaluation.py`
  - Action: Do not edit `live_runner.py`. Inside this test module only, assert a minimal `settings.json` without `care` still builds the agent chat backend and that the constructed backend's `on_http_error` stays `None` ([[backlog/TASK-024-admin-notify-critical-errors/design#Decision 5: Startup ordering in `yoda_chat_bot.py` avoids mutable post-init binding on `Care`|Decision 5]]).
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_live_routing_evaluation.py -k "without_care or on_http_error or live_runner"`
  - Commit: `test(TASK-024): 5.2 live runner care exemption`

**Checkpoint Stage 5:** `.venv/bin/python -m pytest`

## FR coverage

| FR | Steps | Tests / check |
|----|-------|---------------|
| FR-1 | 1.1, 5.1, 5.2 | `tests/test_care.py -k parse_settings`; `tests/test_care.py -k "main or care"`; `tests/test_inference_catalog.py -k repo_settings`; `tests/test_live_routing_evaluation.py -k without_care` |
| FR-2 | 1.1, 3.1, 3.2, 3.3, 4.1, 4.2, 4.3 | `tests/test_care.py -k is_critical_status`; `tests/test_openrouter_api.py`; `tests/test_embeddings_api.py`; `tests/test_mistral_api.py`; `tests/test_cloudflare_api.py`; `tests/test_tavily_api.py`; `tests/test_speech_api.py` |
| FR-3 | 1.1, 2.2 | `tests/test_care.py -k "should_send_alert or prepare_http_error_alert or notify_http_error"` |
| FR-4 | 1.1, 2.1 | `tests/test_care.py -k "prepare_http_error_alert or send_alert or parse_mode"` |
| FR-5 | 2.2, 3.1, 3.2, 4.1, 4.2, 4.3 | `tests/test_care.py -k notify_http_error`; façade tests assert the original `ValueError` / `HTTPStatusError` / `MistralError` / Tavily error / `""`; full suite keeps user replies capability-agnostic |
| FR-6 | 3.1, 3.2, 3.3, 4.1, 4.2, 4.3, 5.1, 5.2 | constructor defaults on the six façades and both factories; `tests/test_care.py -k "main or import_boundary"`; `tests/test_live_routing_evaluation.py -k on_http_error` |

## Rollback & risks

- Code and `settings.json`: `git revert`.
- Cooldown state is process memory only; revert needs no Redis or ChromaDB cleanup.

## Definition of Done

- [x] All plan steps checked
- [x] All FR acceptance criteria covered by tests and passing
- [x] Full suite green: `.venv/bin/python -m pytest`
- [x] IODA + coding guidelines (AGENTS.md) respected
- [x] Repo `settings.json` contains `care.admin_chat_id` and `care.cooldown_seconds`
