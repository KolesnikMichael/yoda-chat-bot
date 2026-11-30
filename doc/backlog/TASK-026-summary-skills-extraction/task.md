---
id: TASK-026
epic: 
title: "summary skills extraction"
status: done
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

Restore mechanical capability tags on archived summaries so `recall_conversation`'s `skills` filter matches chunks compressed after grounded delivery. `SummarizerCore.extract_skills` still parses a legacy `Tools used:` clause. `DeliveryCore.build_instruction` no longer writes that clause; it writes `GROUNDED DELIVERY:` lines whose `operation=` value is a capability-neutral `UserOperation`. Chunks compressed since that change persist `skills=""`, a filtered recall misses, and the skill retries once with the filter removed.

Target outcome: new compressions store the closed operation-token set below. The recall skill spec names that same set, so the executor emits tokens that hit new rows. User-visible replies stay free of skill, tool, and storage names.

## Context (as-built baseline)

- `DeliveryCore.build_payload` / `build_instruction` (`yoda/mind/agent/core/delivery_core.py`) emit `GROUNDED DELIVERY:` with `operation=<UserOperation.value>` and, for a scheduled dynamic job, `scheduled_operation=<UserOperation.value>`. `Mind._deliver_via_core` appends that string as `kind="task_result"`. `Message.to_llm_dict` sends only role and text.
- `UserOperation` (`yoda/mind/agent/data/outcome_data.py`): `requested_work`, `retrieve_information`, `schedule_work`, `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, `deliver_stored_message`, `recall_history`. `OutcomeCore` maps skills and tools onto these values. A message job is `schedule_work` with no `scheduled_operation`; a dynamic task job also carries `scheduled_operation`. Reminder fire is `StaticMessageDelivery` → `deliver_stored_message`. Clarification and `notify_scheduled_failure` use `requested_work`.
- `SummarizerCore.extract_skills` (`yoda/mind/memory/summarizer.py`) unions names from a `Tools used:` clause on `task_result` text (`none` and a missing clause contribute nothing). `SummarizerProvider.summarise` passes that list through `SummarizerResult`. Tests in `tests/test_summarizer.py` cover the legacy clause only.
- Evicted summaries persist comma-joined `skills` in Chroma metadata and on the inline-summary envelope. `SummaryStoreCore.filter_and_select_hits` matches `skills` by case-insensitive exact token (OR within the list, AND with other active dimensions). `RecallConversationTool` forwards the model's `skills` list unchanged. `yoda/mind/agent/skills/specs/recall_conversation.md` calls `skills` an optional soft filter and does not name allowed tokens; on zero hits the workflow retries once with soft filters removed.
- `doc/design/chat-context-management.md` ("Skill names in task results") still says `skills` is parsed from `Tools used:`, and that grounded-delivery lines and reminder-style `task_result` lines contribute none. `doc/specs/conversation-memory.md` already requires optional capability filters on on-demand recall and forbids exposing internal names. ADR-004 rejects reading operation identity back out of display text and forbids putting skill or tool names in user-visible delivery.
- Conversation stash (`CONVERSATION_STASH_SCHEMA_VERSION = 3`) round-trips `Message` via `asdict`. Restore keeps known dataclass fields and fills missing ones from defaults. Adding an optional field with a default loads old checkpoints without a schema bump.
- Pre-change Chroma rows hold either legacy skill/tool names or `skills=""`. Backfill is out of scope; a filtered query against those rows still misses once and uses the existing relaxed retry.

## Scope boundary

**In scope:**
- `DeliveryCore` derives a sorted capability-tag list from the `DeliveryPayload` it already builds. `Mind` passes that list onto the `task_result` `Message`. `to_llm_dict` does not render it. Prompt text of `GROUNDED DELIVERY:` stays unchanged.
- `SummarizerCore.extract_skills` unions those tags. The legacy `Tools used:` parser stays for any pre-change `task_result` still in the live window.
- `recall_conversation.md` lists the closed token vocabulary the executor may pass as `skills`. `SummaryStoreCore` matching stays case-insensitive exact token equality.
- Update the mechanical-extraction paragraph in `doc/design/chat-context-management.md`.
- Unit tests for tag derivation and `extract_skills` on tagged `task_result` messages (including exclusions), plus recall filtering against those tokens.

**Out of scope:**
- Backfilling Chroma collections already stored with `skills=""` or with legacy skill/tool names.
- Re-introducing internal tool or skill names into `GROUNDED DELIVERY:` prompt text (ADR-004).
- Renaming the `skills` field, changing filter semantics, bumping the conversation-stash schema, or adding `settings.json` / CLI surface.
- A new external guarantee in `doc/specs/`. Behavioral delta is `None (internal slice).`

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

Spawned as a follow-up from `TASK-009` design/review/close-out (`2026-11-30`). Explored `2026-11-30`. Expected pipeline track: **S direct** (`plan_needed: no`).

Settled decisions:

- **Source of tags.** Structured field on `Message`, filled at delivery time from `DeliveryPayload`. Do not parse `operation=` out of `GROUNDED DELIVERY:` text (header and untrusted JSON both contain it, and `scheduled_operation=` collides with a naive `operation=` search). ADR-004 already rejects recovering operation identity from display text.
- **Which deliveries are tagged.** `status` of `success` or `failure` only. Store `operation`, plus `scheduled_operation` when it is set. Drop `requested_work` and `deliver_stored_message`. A scheduled reminder is tagged `schedule_work` at creation; the later reminder fire is untagged. A failed lookup is tagged with its operation (for example `retrieve_information`). A clarification is untagged.
- **Vocabulary written to Chroma and taught to the recall skill.** `retrieve_information`, `schedule_work`, `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, `recall_history`. Case-insensitive exact match, already implemented. Legacy `Tools used:` tokens remain readable by the old parser and are not added to the skill spec.
- **Persistence.** Optional message field, default empty. Old Redis stash payloads load as untagged. New Chroma writes use the vocabulary above. Rows already stored are left as they are.
- **External contract.** `None (internal slice).` `doc/specs/conversation-memory.md` already requires capability filters. Update `doc/design/chat-context-management.md` only.
