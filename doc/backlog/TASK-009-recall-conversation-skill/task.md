---
id: TASK-009
epic: EPIC-001
title: "recall conversation skill"
status: todo
priority: medium
size: S
created: 2026-06-09
updated: 2026-11-29
tags:
  - chat-context
---

# TASK-009: recall conversation skill

## Description

Add the agent skill `recall_conversation(query, k, optional filters)` — embed the query → Chroma search in the per-chat collection → return the top-K evicted summaries to the agent as a system message / `task_result`. Yoda does not call recall on every turn; only on an explicit agent task. Retrieved text is **not** promoted into the inline summary list.

## Epic

Part of [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] — read the epic (decomposition, Delivery profile) and its master design first for cross-task context.

## Master design

- [[backlog/EPIC-001-chat-context-management/chat_context_management#Recall path|chat_context_management#Recall path]]
- [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]] (recall returns derived summaries from Chroma only)

## Scope boundary

**In scope:**
- skill spec + implementation: `recall_conversation(query, k=5, filters?)`, following the agent skill conventions in `yoda/mind/agent/AGENTS.md`
- `EmbeddingProvider.embed` + `VectorProvider.search` with optional filters (`participants`, `skills`, `topics`, `created_at` range)
- agent-side wiring (skill registration, public description if needed)
- tests: recall finds an evicted summary; the result is visible via `task_result`, not in the inline tail

**Out of scope:**
- promotion of retrieved summaries into `Conversation.messages`
- in-process LRU cache keyed by `summary_id`
- changes to compression / outbox / apply

## Related documents

- [[backlog/TASK-009-recall-conversation-skill/requirements|requirements]] — requirements and acceptance criteria
- [[backlog/TASK-009-recall-conversation-skill/design|design]] — architectural solution
- [[backlog/TASK-009-recall-conversation-skill/plan|plan]] — implementation plan
- [[backlog/TASK-009-recall-conversation-skill/review|review]] — plan-compliance gate (verdict + findings)
- [[backlog/EPIC-001-chat-context-management/chat_context_management|chat_context_management]] — master design
- [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] — epic decomposition and master design

## Dependencies

- Depends on: [[backlog/TASK-008-summary-store-and-outbox-flush/task|TASK-008]]
- Blocks: —

## Notes

The program's final stage. A cold path — not a blocker for launching compression (the milestone is at TASK-006).
