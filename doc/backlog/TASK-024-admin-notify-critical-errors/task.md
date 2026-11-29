---
id: TASK-024
epic: 
title: "admin notify critical errors"
status: todo
priority: medium
size: 
created: 2026-11-29
updated: 2026-11-29
tags: []
---

# TASK-024: admin notify critical errors

## Description

For instance, when an external provider answers 400, 401, 402, 403, 404, 410, or 422, the bot logs the failure and the user sees a generic safe failure or a silent tool error. The operator finds out only by reading logs, which is how dead credentials and removed models stay unnoticed. This task adds an operator notification for these status codes, across every provider façade the bot calls, without putting provider details into the user's chat.

## Context (as-built baseline)

There is no admin identity in `settings.json` and no outbound path that messages the operator. Provider failures stop at `logger.error` / `logger.warning`, then become a `ValueError` or a failed `ToolResult`.

| Boundary | What happens on HTTP error today |
|----------|-----------------------------------|
| `OpenRouterApi` | `logger.error("OpenRouter HTTP %s: …")`, then `ValueError` with the status code |
| `EmbeddingsApi` | same pattern: log body excerpt, raise `ValueError` |
| `CloudflareApi` | `raise_for_status()` only; `TextToImageTool` logs `logger.warning` |
| `MistralApi` | SDK exception, no status-specific notify |
| Tavily (`web_search`, `web_extract`) | `logger.warning` in the tool, no status-specific notify |
| Speech | provider errors stay in the perception path |
| User chat | grounded delivery stays capability-agnostic (ADR-004): no status codes, provider names, or response bodies |

`doc/backlog/main.md` already lists "Admin notifications" and a broad "error handling + admin notification" note. This task builds the admin-notification backbone.

## **Proposal**

- Detect HTTP 400, 401, 402, 403, 404, 410, and 422 from external providers the bot calls (chat, vision, embeddings, speech, image generation, web search, web extract).
- Admin destination is `settings.json` → `care.admin_chat_id` (example: `"443353331"`).
- The notice carries the status code and one locator — provider, endpoint, class, or model, whichever is easy to pass through and safe in Telegram Markdown. The wording stays easy to localize; the concrete text is fixed in requirements.
- Logging itself stays intact.
- Repeated identical failures must not spam the admin. The dedup key is a design question; how long a duplicate is suppressed is a requirements question.
- A failure of the admin notification itself must not break the caller: the user turn, a scheduled job, or maintenance.

## Scope boundary

**In scope:**
- 

**Out of scope:**
- 

## Related documents

- [[backlog/TASK-024-admin-notify-critical-errors/requirements|requirements]] — requirements and acceptance criteria
- [[backlog/TASK-024-admin-notify-critical-errors/design|design]] — architectural solution
- [[backlog/TASK-024-admin-notify-critical-errors/plan|plan]] — implementation plan
- [[backlog/TASK-024-admin-notify-critical-errors/review|review]] — plan-compliance gate (verdict + findings)

## Dependencies

- Depends on: <!-- [[TASK-XXX]] -->
- Blocks: <!-- [[TASK-XXX]] -->

## Notes

- HTTP 200 with a provider-level `success: false` (Cloudflare) stays out of this task.
- Where the status is observed, and how the notice reaches Telegram, is left to design.
