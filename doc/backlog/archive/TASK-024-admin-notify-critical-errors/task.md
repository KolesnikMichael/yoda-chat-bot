---
id: TASK-024
epic: 
title: "admin notify critical errors"
status: done
priority: medium
size: M
created: 2026-11-29
updated: 2026-11-30
tags: []
---

# TASK-024: admin notify critical errors

## Description

When an external provider answers with a non-transient client/configuration/quota HTTP error (`400`, `401`, `402`, `403`, `404`, `410`, `422`, plus Tavily's quota/limit codes `432` and `433`), the bot currently logs (or silently swallows) the failure while the user sees a generic capability-agnostic failure or empty transcription. Operators only discover dead credentials, exhausted credits, or retired models by reading logs. This task adds a deduplicated, fail-safe plain-text Telegram alert to `care.admin_chat_id` across every external HTTP provider façade the bot calls, without leaking provider details into user chats or user/secret data into admin alerts.

## Context (as-built baseline)

There is no `care` block in `settings.json` and no outbound operator-notification path. External HTTP provider failures are observed differently across the six façades in `yoda/api/`:

| Boundary | What happens on HTTP error today |
|----------|-----------------------------------|
| `OpenRouterApi` (`yoda/api/openrouter_api.py`) | `httpx` `raise_for_status()` → `logger.error("OpenRouter HTTP %s: %s", status, body[:2000])` → raises `ValueError` |
| `EmbeddingsApi` (`yoda/api/embeddings_api.py`) | `httpx` `raise_for_status()` → `logger.error("Embeddings HTTP %s: %s", status, body[:2000])` → raises `ValueError` |
| `CloudflareApi` (`yoda/api/cloudflare_api.py`) | `httpx` `raise_for_status()` directly; `TextToImageTool` catches `Exception`, logs `logger.warning`, returns failed `ToolResult` |
| `MistralApi` (`yoda/api/mistral_api.py`) | `mistralai` raises `MistralError` subclasses (`SDKError`, `HTTPValidationError`) carrying `.status_code: int`; no notify |
| `TavilyApi` (`yoda/api/tavily_api.py`) | `AsyncTavilyClient` maps `400`→`BadRequestError`, `401`→`InvalidAPIKeyError`, `403`/`432`/`433`→`ForbiddenError` (without `.status_code`), and other codes via `httpx` `raise_for_status()`; tools catch `Exception` and log `logger.warning` |
| `SpeechApi` (`yoda/api/speech_api.py`) | `speech_recognition` `recognize_google` catches `urllib.error.HTTPError` and raises `RequestError(e.reason)` (dropping `e.code`), which `SpeechApi` catches and turns into `""` without logging |
| `TelegramBot.send_message` (`yoda/embodiment/telegram_bot.py`) | Sleeps `3 × 1s` with `TYPING` chat actions and calls `TelegramApi.send_message(..., parse_mode="Markdown")` (legacy Markdown v1 breaks on unescaped `_` in model/tool names) |
| `live_runner.py` (`yoda/mind/evaluation/live_runner.py`) | Builds chat backend via `build_chat_backend(resolved)` under network isolation (Telegram calls are forbidden by spec) |
| User chat | Grounded delivery stays capability-agnostic (`ADR-004`): no status codes, provider names, or response bodies |

`doc/backlog/main.md` lists "Admin notifications" and broader error-handling items; this task delivers the critical-HTTP admin-notification backbone.

## Scope boundary

**In scope:**
- Validate `settings.json` → `care.admin_chat_id` (required on main bot startup, string or int numeric chat ID normalized to `int`, fail-fast on missing/invalid) and `care.cooldown_seconds` (positive integer seconds, defaulting to `3600` when omitted, fail-fast on invalid/non-positive/boolean values; committed in repo `settings.json` under `care`).
- Detect critical HTTP status codes `{400, 401, 402, 403, 404, 410, 422, 432, 433}` across all six external HTTP provider façades: `OpenRouterApi`, `MistralApi`, `EmbeddingsApi`, `CloudflareApi`, `TavilyApi` (`search` and `extract`, preserving exact HTTP status via `httpx` client/hook or error mapping), and `SpeechApi` (preserving `urllib.error.HTTPError.code` while keeping `""` return semantics on failure).
- Implement an IODA-compliant `Care` slice (`Data` + `Core` + outbound `Portal`/plain-text `TelegramApi` support + `Integration`) wired into the six `API` façades via an optional async callback (`None` by default so unit tests and `live_runner.py` stay isolated and unchanged).
- Deduplicate repeated alerts in process memory per `(provider, locator, status_code)` for `care.cooldown_seconds` (resets on bot restart).
- Deliver concise English plain-text admin notices (`parse_mode=None`, bypassing typing-indicator delays) containing only status code, provider, and locator (model name or endpoint/operation) — centralized in `Core` for easy localization and free of secrets, response bodies, or user/chat data (`ADR-000`).
- Isolate admin-notification failures (`try/except` with warning log) so a failed Telegram alert never breaks a user turn, scheduled job, or maintenance subroutine, while preserving existing logging and caller error behavior.
- Update `doc/specs/inference-and-operations.md` via `Behavioral delta` at close-out.

**Out of scope:**
- HTTP `200` responses with provider-level `success: false` payloads (e.g. Cloudflare JSON error envelopes).
- Transient/rate-limit/server HTTP statuses (`429`, `5xx`), network timeouts, DNS/connection errors, Redis errors, ChromaDB errors, or local file errors.
- Persisting alert deduplication state across restarts in Redis.
- Adding new top-level `try/except` recovery around `Mind._handle_agent_task` / `_reply_and_send` (tracked separately in `doc/backlog/main.md`).
- Alerting during `live_runner.py` routing evaluation runs.

## Related documents

- [[backlog/TASK-024-admin-notify-critical-errors/requirements|requirements]] — requirements and acceptance criteria
- [[backlog/TASK-024-admin-notify-critical-errors/design|design]] — architectural solution
- [[backlog/TASK-024-admin-notify-critical-errors/plan|plan]] — implementation plan
- [[backlog/TASK-024-admin-notify-critical-errors/review|review]] — plan-compliance gate (verdict + findings)

## Dependencies

- Depends on: <!-- [[TASK-XXX]] -->
- Blocks: <!-- [[TASK-XXX]] -->

## Notes

- **Settled observable decisions (2026-11-30):**
  - **Operator settings (`settings.json → care`):**
    - `care.admin_chat_id`: **required** on main bot startup (both normal and `--test` modes). Accepts a numeric string (e.g. `"443353331"`) or integer (`443353331`), normalized to `int`; missing `care`, missing/blank/boolean/non-numeric `admin_chat_id` fails fast with `ValueError` before starting Telegram polling. `live_runner.py` does **not** require `care` and never sends Telegram alerts.
    - `care.cooldown_seconds`: configurable under `care` in `settings.json` with default `3600` (1 hour) when omitted; non-integer / boolean / `<= 0` values fail fast at startup. Repo `settings.json` includes `care` with `cooldown_seconds: 3600`.
  - **Critical status set:** `{400, 401, 402, 403, 404, 410, 422, 432, 433}` (`432` and `433` cover Tavily plan/key/paygo quota exhaustion).
  - **Deduplication:** In-memory monotonic TTL (`care.cooldown_seconds`, default `3600s`) keyed by `(provider, locator, status_code)`. Resets on process restart; zero Redis or Chroma persistence impact.
  - **Notice UX & privacy (`ADR-000` / `ADR-004`):** Concise English plain text sent directly via Telegram (`parse_mode=None`, no `TYPING` sleep), formatted in one `Core` template function for straightforward localization. Carries status code + provider + locator only — never API keys, raw response bodies, user IDs, user chat IDs, or message text. User-facing chat behavior stays unchanged and capability-agnostic.
  - **Architectural approach:** Dedicated `Care` slice (`Data` + `*Core` + outbound `*Portal` / `TelegramApi` plain-text send + `Integration`) injected into the six `yoda/api/*` façades as an optional async error hook (`None` by default) at wiring in `yoda/yoda_chat_bot.py` (`API` modules never import `Care`, `*Core`, or `TelegramApi`).
  - **Spec impact (`Behavioral delta`):** Targets `doc/specs/inference-and-operations.md`:
    - `MODIFIED` `### Fail-fast startup configuration validation` (include `care.admin_chat_id` and `care.cooldown_seconds` validation on main bot startup while keeping live-eval CLI exempt).
    - `ADDED` `### Critical provider HTTP error notifications to operator` (critical status set incl. `432`/`433`, plain-text privacy-safe alert to `care.admin_chat_id`, in-memory `care.cooldown_seconds` suppression, and caller-safe failure isolation).

