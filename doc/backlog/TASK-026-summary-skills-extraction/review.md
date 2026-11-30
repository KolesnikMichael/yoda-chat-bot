---
id: TASK-026
doc: review
updated: 2026-11-30
verdict: pass-with-follow-ups
pytest: pass
---

# TASK-026: summary skills extraction — Review

← [[backlog/TASK-026-summary-skills-extraction/task|Back to task]] | [[backlog/TASK-026-summary-skills-extraction/design|Design]] | [[backlog/TASK-026-summary-skills-extraction/plan|Plan]]

Filled by **review-task**. Handoff to **implement-task** (`verdict: fix`) or **close-task** (`pass` / `pass-with-follow-ups` / `waived`).

## Scope

Branch `feat/TASK-026-summary-skills-extraction`; active contract is the plan track (`plan.md` all steps `[x]`, `last_step: 5.2`) + `design.md` + `requirements.md`. No commits on the branch vs `main`; all work is uncommitted in the working tree.

- 19 modified files: 9 production/spec/protocol paths + 6 tests/fakes + 4 task docs.
- Production: `yoda/mind/agent/data/outcome_data.py` (`DeliveryPayload.scheduled_operation`), `yoda/mind/agent/core/delivery_core.py` (`_CLOSED_CAPABILITY_TAGS`, `capability_tags`, `_success_payload` copy), `yoda/mind/memory/data/message.py`, `yoda/mind/memory/data/conversation.py`, `yoda/mind/memory/memory.py` (`add_conversation_line`, `append_message` only), `yoda/mind/mind.py` (`_deliver_via_core`), `yoda/mind/memory/summarizer.py` (`extract_skills`).
- Spec/protocol: `yoda/mind/agent/skills/specs/recall_conversation.md` (steps 1 and 3), `doc/design/chat-context-management.md` § "Skill names in task results".
- Tests: `tests/fakes.py`, `tests/test_delivery_core.py`, `tests/test_memory_operation.py`, `tests/test_mind_agent_pipeline.py`, `tests/test_summarizer.py`, `tests/test_summary_store_core.py`.
- Matches the `design.md#System impact` inventory exactly. Untouched as designed: `SummaryStoreCore`, `RecallConversationTool`, `ObservingMind._deliver_via_core`, `append_conversation_line`, stash helpers, `CONVERSATION_STASH_SCHEMA_VERSION` (still `3`), `build_instruction`, `doc/specs/*`. No secrets in diff.

## FR matrix

| FR | Code | Test | Status |
|----|------|------|--------|
| FR-1 | `DeliveryPayload.scheduled_operation`; `DeliveryCore._success_payload` copies it; `DeliveryCore.capability_tags` (status gate + `_CLOSED_CAPABILITY_TAGS`, reads only typed fields); `Message.capability_tags` (`default_factory=list`); kw-only pass-through `Conversation.add_message` (`list(... or [])`) → `MemoryCore.add_conversation_line` → `MemoryProvider.append_message` / `FakeMemoryProvider.append_message`; `Mind._deliver_via_core` passes `DeliveryCore.capability_tags(payload)` | `test_delivery_core.py::TestCapabilityTagProjection::test_build_payload_copies_scheduled_operation_on_success_only`, `::test_capability_tags_representative_table` (full table + same-op dedupe + misleading `facts` ignored), `::test_success_task_job_instruction_keeps_scheduled_operation_in_facts_json`; `test_memory_operation.py::test_omitted_capability_tags_stores_empty_list` (incl. copy isolation), `::test_capability_tags_stash_roundtrip_and_missing_key`, `::test_tagged_task_result_to_llm_dict_is_role_and_content`, `::test_conversation_stash_schema_version_stays_3`; `test_mind_agent_pipeline.py::test_agent_task_stores_grounded_delivery_instruction` (success → `["retrieve_information"]`, assistant untagged), `::test_agent_clarification_has_no_success_claims` (`[]`), `::test_deliver_scheduled_reminder_prohibits_live_recomputation` (`[]`) | pass |
| FR-2 | `SummarizerCore.extract_skills`: `task_result` only; stripped non-blank tags added before the unchanged `Tools used:` parse; one set + `sorted`; no allow-list; no text parsing for `operation=` | `test_summarizer.py::test_extract_skills_capability_tags_sorted`, `::test_extract_skills_unions_tags_with_legacy_clause` (dedupe + `none` clause), `::test_extract_skills_ignores_blank_tags_and_non_task_result`, `::test_extract_skills_ignores_grounded_delivery_text`; legacy four `extract_skills` tests unchanged and green | pass |
| FR-3 | `recall_conversation.md` step 1 lists exactly the six tokens + "Pass no other `skills` token."; step 2 single retry unchanged; step 3 bans `skills` tokens in `final_answer`; examples unchanged (no legacy names listed as allowed). `SummaryStoreCore` not edited | `test_summary_store_core.py::test_filter_and_select_hits_closed_vocabulary_skills_case_insensitive`; existing `::test_filter_and_select_hits_and_or_topk_then_chronological` (OR/AND); existing `test_agent.py::test_recall_conversation_relaxes_filters_and_uses_verified_blocks` (single relaxed retry); `test_delivery_core.py::TestCapabilityTagProjection::test_recall_skill_vocabulary_matches_closed_capability_tags` | pass |
| FR-4 | `doc/design/chat-context-management.md` § "Skill names in task results" replaced with the design paragraph verbatim; `participants` and closing soft-filter sentences kept | Doc-only; plan 5.2 verify command re-run: OK (new sentences present, `is parsed from` absent) | pass |

`Behavioral delta`: `None (internal slice).` — consistent. No Telegram-visible text changes: `GROUNDED DELIVERY:` prompt unchanged (pinned by the facts-JSON invariant test), `to_llm_dict` excludes tags, and the recall spec forbids tokens in the reply. `doc/specs/conversation-memory.md` already covers optional capability filters.

IODA: tag policy only in `DeliveryCore` (sync, static, depends on Data only); `Mind` only forwards a Core result into a Provider call; `MemoryProvider` / `MemoryCore` / `Conversation` only copy; `SummarizerCore` does not import delivery types. No Operation → Operation dependency. Type hints on all new params; `@staticmethod` on `capability_tags`; no new log lines (ADR-000 respected). ADR-004 respected: no operation identity recovered from display text.

## Findings

- [x] **Info** — branch `feat/TASK-026-summary-skills-extraction` — all plan steps are `[x]` but none of the per-step commits listed in `plan.md` exist; the full diff is uncommitted in the working tree. Commit before or during **close-task** — `fixed`
- [x] **Low** — `yoda/mind/agent/skills/specs/recall_conversation.md` — the six-token vocabulary and the `final_answer` ban are checked only by the plan's ad-hoc `python -c` verify, not by a pytest regression; a future spec edit could drift from `_CLOSED_CAPABILITY_TAGS` silently (FR-3) — `fixed`

## Follow-ups

- Done: `tests/test_delivery_core.py::TestCapabilityTagProjection::test_recall_skill_vocabulary_matches_closed_capability_tags` pins the recall spec tokens to the tags `DeliveryCore.capability_tags` emits.
- The TASK-026 diff is committed on `feat/TASK-026-summary-skills-extraction` at close-out.

## History

| Date | Verdict | Note |
|------|---------|------|
| 2026-11-30 | pass-with-follow-ups | First review: all FRs pass, scope matches System impact, `pytest` 843 passed; Info (uncommitted work) + Low (no pytest pin on recall spec vocabulary) carried to close-task |
