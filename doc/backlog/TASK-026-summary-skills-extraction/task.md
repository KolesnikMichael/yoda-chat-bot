---
id: TASK-026
epic: 
title: "summary skills extraction"
status: todo
priority: low
size: S
created: 2026-11-30
updated: 2026-11-30
tags:
  - chat-context
  - memory
---

# TASK-026: summary skills extraction

## Description

Restore mechanical `skills` metadata population during conversation compression so archived Chroma summaries carry non-empty capability/operation tags usable by `recall_conversation`'s `skills` filter. Currently `SummarizerCore.extract_skills` (`yoda/mind/memory/summarizer.py`) parses the legacy `"Tools used: ..."` clause from `kind="task_result"` messages, which was removed in `EPIC-002` (`ADR-004`) when `DeliveryCore.build_instruction` replaced it with `GROUNDED DELIVERY:` lines carrying capability-neutral `operation=<UserOperation.value>` (and zero internal tool/skill names). As a result, all chunks compressed post-`EPIC-002` store `skills=[]`, causing `recall_conversation` queries with `skills` filters to miss and fall back to a relaxed retry.

## Scope boundary

**In scope:**
- Decide and implement the post-`EPIC-002` source of capability/operation tags for `SummarizerCore.extract_skills` (e.g. parsing capability-neutral `operation=<...>` from `GROUNDED DELIVERY:` or storing structured metadata on `Message(kind="task_result")` without leaking internal names into prompts per `ADR-004`)
- Align the `skills` filter token vocabulary in `yoda/mind/agent/skills/specs/recall_conversation.md` (and `SummaryStoreCore` / `RecallConversationTool` if needed) with whatever tokens `extract_skills` produces
- Update `doc/design/chat-context-management.md` if the mechanical extraction contract changes
- Unit tests covering `SummarizerCore.extract_skills` on `GROUNDED DELIVERY:` `task_result` messages and end-to-end `skills` filtering during recall

**Out of scope:**
- Backfilling existing Chroma collections already persisted with `skills=""`
- Re-introducing internal tool or skill names into `GROUNDED DELIVERY:` prompt text (`ADR-004`)

## Related documents

- [[backlog/TASK-026-summary-skills-extraction/requirements|requirements]] — requirements and acceptance criteria
- [[backlog/TASK-026-summary-skills-extraction/design|design]] — architectural solution
- [[backlog/TASK-026-summary-skills-extraction/plan|plan]] — implementation plan
- [[backlog/TASK-026-summary-skills-extraction/review|review]] — plan-compliance gate (verdict + findings)
- [[design/chat-context-management|chat-context-management]] — durable chat-context & recall protocol
- [[design/agent-grounded-outcomes|agent-grounded-outcomes]] — `GROUNDED DELIVERY` contract
- [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]] — capability-agnostic delivery invariant

## Dependencies

- Depends on: [[backlog/archive/TASK-009-recall-conversation-skill/task|TASK-009]]
- Blocks: —

## Notes

Spawned as a follow-up from `TASK-009` design/review/close-out (`2026-11-30`).
