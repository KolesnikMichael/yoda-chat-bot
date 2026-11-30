---
id: TASK-024
doc: review
updated: 2026-11-30
verdict: pass-with-follow-ups
pytest: pass
---

# TASK-024: admin notify critical errors — Review

← [[backlog/TASK-024-admin-notify-critical-errors/task|Back to task]] | [[backlog/TASK-024-admin-notify-critical-errors/design|Design]] | [[backlog/TASK-024-admin-notify-critical-errors/plan|Plan]]

Filled by **review-task**. Handoff to **implement-task** (`verdict: fix`) or **close-task** (`pass` / `pass-with-follow-ups` / `waived`).

## Scope

Branch `feat/TASK-024-admin-notify-critical-errors`, uncommitted working tree (no `TASK-024` commits yet). Active contract: **Plan track** (`plan.md` all steps `[x]`, `last_step: 5.2`) + `design.md` + `requirements.md`.

- **Created:** `yoda/care/data.py`, `yoda/care/core.py`, `yoda/care/portal.py`, `yoda/care/care.py` (no `__init__.py`, per accepted assumption); `tests/test_care.py`, `tests/test_tavily_api.py`, `tests/test_speech_api.py`.
- **Edited (code):** `yoda/api/{telegram_api,openrouter_api,mistral_api,embeddings_api,cloudflare_api,tavily_api,speech_api}.py`, `yoda/api/inference/backends.py`, `yoda/yoda_chat_bot.py`.
- **Edited (tests):** `tests/test_{openrouter_api,mistral_api,embeddings_api,cloudflare_api,inference_catalog,live_routing_evaluation}.py`.
- **Config:** `settings.json` contains `care: {admin_chat_id: "443353331", cooldown_seconds: 3600}` (file is gitignored, so it does not appear in the diff).
- Matches the `System impact` inventory 1:1; no out-of-scope edits; `live_runner.py`, `telegram_bot.py`, `doc/specs/*`, and `doc/design/*` untouched (design declares no protocol docs affected). No secrets in the diff.

## FR matrix

| FR | Code | Test | Status |
|----|------|------|--------|
| FR-1 | `CareCore.parse_settings` + `_parse_admin_chat_id` / `_parse_cooldown_seconds` (`yoda/care/core.py`); `main` parses `care` right after `InferenceCatalogCore.resolve_configured` (`yoda/yoda_chat_bot.py`) | `test_care.py::test_parse_settings_normalizes_admin_chat_id_and_defaults_cooldown`, `test_parse_settings_rejects_missing_or_non_dict_care`, `test_parse_settings_rejects_invalid_admin_chat_id`, `test_parse_settings_rejects_missing_admin_chat_id`, `test_parse_settings_rejects_invalid_cooldown`, `test_main_rejects_invalid_care_before_polling` (default + `--test`, asserts no Redis/polling); `test_inference_catalog.py::test_repo_settings_resolve_the_committed_profiles`; `test_live_routing_evaluation.py::test_live_runner_without_care_leaves_on_http_error_unset` | pass |
| FR-2 | `CRITICAL_HTTP_STATUS_CODES` / `CareCore.is_critical_status`; hooks in `OpenRouterApi._message_content`, `MistralApi` (3 methods via `_notify_http_error`), `EmbeddingsApi.embed`, `CloudflareApi.generate_image_bytes`, `TavilyApi._on_response` (httpx response hook), `SpeechApi.speech_to_text` + `_http_status_code` | `test_care.py::test_is_critical_status_accepts_critical_codes` / `_rejects_other_codes`; `test_openrouter_api.py::test_openrouter_on_http_error_reports_status_then_raises`, `_defaults_provider_and_skips_transport_failures`, `_skips_malformed_payload`; `test_mistral_api.py::test_mistral_on_http_error_reports_status_and_reraises` (3 methods), `_skips_non_http_failures`; `test_embeddings_api.py::test_embeddings_on_http_error_*`; `test_cloudflare_api.py::test_cloudflare_on_http_error_reports_status_and_reraises`, `test_cloudflare_success_false_does_not_call_on_http_error`, `_skips_connection_errors`; `test_tavily_api.py::test_tavily_on_http_error_reports_status_and_reraises` (search/extract × 400/401/403/404/429/432/433/500), `_skips_transport_failures`; `test_speech_api.py::*` | pass |
| FR-3 | `CareCore.should_send_alert` / `prepare_http_error_alert` (sync timestamp claim), `CareState.last_sent_at` dict, injectable `clock` on `Care` | `test_care.py::test_should_send_alert_reads_cooldown_without_mutating`, `test_prepare_http_error_alert_records_timestamp_and_formats_plain_text`, `test_notify_http_error_suppresses_inside_cooldown_and_refreshes_after`, `test_notify_http_error_alerts_independent_keys`, `test_notify_http_error_concurrent_same_key_sends_once`, `test_prepare_http_error_alert_state_is_process_memory_only` | pass |
| FR-4 | `CareCore.format_critical_http_alert` (single template, status/provider/locator only); `CarePortal.send_alert` → `TelegramApi.send_message(..., parse_mode=None)` without typing; `TelegramApi.send_message` keyword-only `parse_mode="Markdown"` default | `test_care.py::test_prepare_http_error_alert_records_timestamp_and_formats_plain_text` (locator with `_ / : @`), `test_send_alert_uses_plain_parse_mode_without_typing`, `test_telegram_api_parse_mode_defaults_to_markdown`, `test_telegram_bot_send_message_keeps_markdown_and_typing` | pass |
| FR-5 | `Care.notify_http_error` `try/except Exception` → `logger.warning`; façades keep `logger.error` + `ValueError` / re-raise original / `""` | `test_care.py::test_notify_http_error_failed_send_stays_inside_cooldown`, `test_notify_http_error_ignores_non_critical_status`; façade tests assert original `ValueError` (with `caplog` on `OpenRouter HTTP 401`), `httpx.HTTPStatusError`, `MistralError`, Tavily/httpx errors, and `""`; user-chat paths unchanged (full suite green) | pass |
| FR-6 | Optional `on_http_error=None` on all six façades + both factories; `provider_id` forwarding in `backends.py`; single `care.notify_http_error` injected in `main` into 5 catalog clients + Speech/Tavily/Cloudflare | `test_inference_catalog.py::test_build_chat_backend_returns_the_matching_facade` (defaults `None`), `test_build_chat_backend_forwards_provider_id_and_on_http_error`, `test_build_embeddings_api_forwards_provider_id_and_on_http_error`; `test_care.py::test_main_wires_one_shared_http_error_callback`, `test_api_import_boundary_excludes_care_portal_and_foreign_core`; `test_speech_api.py::test_speech_to_text_returns_transcript` (default `None`); pre-existing façade tests unchanged and green | pass |

**Behavioral delta:** As-built behavior matches both blocks targeting `doc/specs/inference-and-operations.md` — `MODIFIED` *Fail-fast startup configuration validation* (care validated before any Redis/Chroma/polling, error names `care` / `care.admin_chat_id` / `care.cooldown_seconds`, live-eval CLI exempt) and `ADDED` *Critical provider HTTP error notifications to operator* (critical set incl. `432`/`433`, plain-text privacy-safe alert, per-tuple in-memory cooldown, non-critical/transport failures silent, delivery failures logged at warning and isolated, live eval never alerts). No Python class/method/IODA names leaked into the delta text.

**IODA & guidelines:** `CareCore` is sync/static and depends only on Data; `CarePortal` depends only on `TelegramApi` (API); `Care` (Integration) only orchestrates Core + Portal with exception isolation; no Operation→Operation dependency; no `yoda/api/*` module imports `yoda.care`, a `*Portal`, `TelegramApi`, or a foreign `*Core` (AST-tested). Type hints present; fail-fast validation without fallbacks; warning log carries only provider/locator/status + exception text (no user data, `ADR-000`).

## Findings

- [x] **Low** — `yoda/api/tavily_api.py` / `TavilyApi.__init__` — when no `http_client` is injected, the façade builds its own `httpx.AsyncClient`, so `AsyncTavilyClient` no longer applies `TAVILY_HTTP_PROXY` / `TAVILY_HTTPS_PROXY`. Standard `HTTP(S)_PROXY` via `trust_env` still works. Operator accepted this; documented in `doc/runbooks/settings.md` (FR-2 / Decision 3) — `fixed`
- [x] **Low** — `tests/test_tavily_api.py::test_tavily_default_client_attaches_response_hook` covers the production `http_client=None` path and asserts the response hook is attached to the client `TavilyApi` creates (FR-2 / plan 4.2) — `fixed`
- [ ] **Info** — `tests/test_care.py::test_main_wires_one_shared_http_error_callback`, `test_main_rejects_invalid_care_before_polling`, `tests/test_inference_catalog.py::test_repo_settings_resolve_the_committed_profiles` — depend on the local, gitignored `settings.json` (the expected count of 8 hooks assumes all five catalog profiles are OpenRouter-backed; `MistralApi` is not wrapped). Requirements/plan wording "committed/repo `settings.json`" is inaccurate since the file is untracked; pre-existing pattern, not a regression (FR-1 / FR-6) — `open`

## Follow-ups

- Tavily-specific proxy env vars stay unused. Standard `HTTP(S)_PROXY` still applies, and `doc/runbooks/settings.md` says so.
- Default-client hook coverage is `test_tavily_default_client_attaches_response_hook`.
- `doc/runbooks/settings.md` documents the required `care` block and the rest of `settings.json`. Tests that read the gitignored local file remain an accepted pattern.

## History

| Date | Verdict | Note |
|------|---------|------|
| 2026-11-30 | pass-with-follow-ups | Full pytest green (953 passed); all FR-1…FR-6 pass; 2 Low + 1 Info follow-ups (Tavily env-proxy drop, default-client hook test gap, tests rely on gitignored `settings.json`). |
