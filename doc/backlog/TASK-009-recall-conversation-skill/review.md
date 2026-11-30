---
id: TASK-009
doc: review
updated: 2026-11-30
verdict: pass-with-follow-ups
pytest: pass
---

# TASK-009: recall conversation skill — Review

← [[backlog/TASK-009-recall-conversation-skill/task|Back to task]] | [[backlog/TASK-009-recall-conversation-skill/design|Design]] | [[backlog/TASK-009-recall-conversation-skill/plan|Plan]]

Filled by **review-task**. Handoff to **implement-task** (`verdict: fix`) or **close-task** (`pass` / `pass-with-follow-ups` / `waived`).

## Scope

- **Branch:** `feat/EPIC-001-chat-context-management` (shared epic branch). No `TASK-009` commits yet — all work is uncommitted in the working tree.
- **Active contract:** Full track — `plan.md` (Stages 1–8, all `- [x]`, `last_step: 8.2`) + `design.md` (`plan_needed: yes`, Interfaces, Key decisions, System impact) + `requirements.md` (FR-1…FR-7; `Behavioral delta` owned by `epic.md`).
- **Diff:** 33 modified + 4 new files (≈2.5k insertions). Production: `yoda/mind/memory/{vector.py,summary_store_core.py,data/summary_search_hit.py}`, `yoda/mind/agent/{core/outcome_core.py,core/delivery_core.py,data/outcome_data.py,data/agent_data.py,session_provider.py,tools/recall_conversation_tool.py,skills/specs/recall_conversation.md}`, `yoda/mind/cognition.py`, `yoda/mind/evaluation/{data.py,live_fakes.py,live_evaluation.py}`, `yoda/yoda_chat_bot.py`. Docs: `doc/design/agent-grounded-outcomes.md`, `epic.md#Behavioral delta` (TASK-009 block, `synced: no`), task docs. Tests/fixtures: every path in `design.md#System impact`.
- **System impact parity:** every listed path is touched; no unplanned production files. `settings.json`, CLI, Redis/Chroma schemas, `mind.py`, compression/summarizer/outbox code, and `doc/specs/*` are untouched (Out of scope respected). No secrets in the diff. `corpus-v1.json` regenerates identically from `build_corpus.py` and has zero banned identifiers.

## FR matrix

| FR | Code | Test | Status |
|----|------|------|--------|
| FR-1 | `VectorProvider.search`, `_unflatten_csv` (`vector.py`); `SummarySearchHit` (Data); `StubVectorProvider.search` / metadata retention (`tests/fakes.py`) | `test_vector_provider.py::test_vector_provider_search_absent_and_empty_create_nothing`, `::test_vector_provider_search_unfiltered_and_filtered_n_results`, `::test_vector_provider_search_is_isolated_by_chat_id`, `::test_vector_provider_search_decrypts_documents`, `::test_stub_vector_provider_search_ranks_l2_and_keeps_metadata` | pass |
| FR-2 | `SummaryStoreCore.parse_period_bounds` / `has_active_filters` / `filter_and_select_hits` / `deduplicate_and_sort_hits` / `format_archived_summary(ies)`; Data helpers in `summary_search_hit.py` | `test_summary_store_core.py::test_parse_period_bounds_normalizes_dates_and_rejects_bad_ranges`, `::test_filter_and_select_hits_and_or_topk_then_chronological`, `::test_filter_and_select_has_active_filters_ignores_blank_dimensions`, `::test_deduplicate_archived_hits_keeps_first_and_sorts`, `::test_format_archived_summaries_joins_blocks`, `::test_format_archived_summary_block_uses_archived_header`, `::test_summary_chronological_sort_key_orders_parsed_before_unparseable` | pass |
| FR-3 | `RecallConversationTool` / `RecallConversationParams` (`terminal = False`, Embedding + Vector only); `ToolResult.recall_facts` | `test_recall_conversation_tool.py::test_recall_schema_excludes_identity_and_storage_fields`, `::test_recall_validation_failures_do_not_embed`, `::test_recall_success_attaches_formatted_facts_and_debug_log`, `::test_recall_zero_matches_is_successful_empty_evidence`, `::test_recall_provider_errors_return_failure_without_facts`; `test_outcome_core.py::test_tool_result_rejects_recall_facts_on_failure` | pass |
| FR-4 | `skills/specs/recall_conversation.md` (`public: false`, `max_iterations: 4`, selection contrasts, soft-filter retry, `mode` JSON examples); `INTENT_CLASSIFICATION_PROMPT` recall cue | `test_skill_catalog.py::test_recall_conversation_skill_is_private_and_relaxes_filters`, `::test_production_public_summaries_excludes_manage_user_data`; `test_cognition_intent.py::test_recall_intent_cue_keeps_ordinary_chat_on_chat` | pass |
| FR-5 | `OutcomeCore` (`_SKILL_OPERATION`, `_TOOL_EVIDENCE`, `evidence_from_results`, `_success_from_recall`); `DeliveryCore` (`_success_payload` recall branches, `_ARCHIVED_HISTORY_RULE` / `_NO_ARCHIVED_MATCHES_RULE`); recall enums/DTOs in `outcome_data.py`; `_decode_outcome_evidence`; `agent-grounded-outcomes.md` (Evidence gating rule 6 + Delivery) | `test_outcome_core.py::test_recall_history_evidence_maps_archived_summaries_and_no_archived_matches`, `::test_no_archived_matches_finish_and_ungrounded_recall_is_transient`, `::test_outcome_evidence_recalled_summaries_only_on_recall_kinds`; `test_delivery_core.py::TestDeliveryCoreInstruction::test_archived_summaries_timeline_instruction_hides_internal_names`, `::test_no_archived_matches_instruction_uses_current_chat_context`, `::test_non_recall_instruction_wording_stays_verbatim`; `test_agent_session.py::test_save_and_load_roundtrip_recalled_summaries`; `test_mind_agent_pipeline.py::test_recall_delivery_keeps_inline_summaries_and_states_timeline`, `::test_recall_no_archived_matches_delivery_uses_current_chat_context`; `test_agent.py::test_recall_conversation_provider_error_finishes_transient` | pass |
| FR-6 | `yoda_chat_bot.py` registration; `RecordedToolResult.recall_facts`; both `RecordedToolProvider`s forward facts; `harness.py` / `live_evaluation.py` register tool with no-op / `FailOnCall` stubs; corpus `1.2.0` with EN matched + RU empty cases | `test_routing_corpus.py::test_corpus_fixture_loads` (`1.2.0`), `::test_corpus_contains_required_contrastive_families`, `::test_corpus_covers_all_discovered_skills`; `test_routing_evaluation.py`; `test_live_routing_evaluation.py`; `test_outcome_core.py::test_recorded_tool_result_recall_facts_defaults_to_none` | pass |
| FR-7 | — (tests across all layers) | `test_agent.py::test_recall_conversation_relaxes_filters_and_uses_verified_blocks` (0 hits → relaxed retry → verified blocks, model prose ignored); `test_mind_agent_pipeline.py::test_chat_intent_does_not_call_recall_embed_or_search`; plus all tests above; full suite `.venv/bin/python -m pytest` → 831 passed, no network | pass |

**Behavioral delta (`epic.md`, `realized_by: TASK-009`, `synced: no`):** as-built behavior matches all three scenarios — ordinary chat turns never reach embedding/search; explicit recall searches only `<collection_prefix><chat_id>`, delivers chronological archived blocks positioned before inline summaries, and leaves inline `summary` messages untouched; empty recall falls back to inline context or a natural "do not recall". No Python class/method/DTO/IODA names leaked into the delta (only the existing `collection_prefix` operator setting).

**IODA & guidelines:** `VectorProvider` imports Data only (no Core); `SummaryStoreCore`, `OutcomeCore`, `DeliveryCore` are sync `@staticmethod` and depend only on Data (shared helpers live in `summary_search_hit.py`); no Operation → Operation imports. `RecallConversationTool` composes Providers + Core as existing tools do (`schedule_*_tool` → `ScheduleCore`, `delete_user_data_tool` → Providers). Query text and match ids are logged at `logger.debug` only (`ADR-000`); safe failures and delivery rules carry no internal skill/tool/storage names (`ADR-004`); the control-plane rules stay outside `<delivery_data trust="untrusted">` (`ADR-003`). Fail-fast validation of `chat_id`, `query`, `k`, and period bounds runs before any embedding call.

## Findings

- [x] **Low** — `yoda/mind/agent/core/delivery_core.py` / `GROUNDED_DELIVERY_RULES_TEMPLATE` — `_ARCHIVED_HISTORY_RULE` and `_NO_ARCHIVED_MATCHES_RULE` are concatenated with no separator after `"...<untrusted_delivery_payload>."` (hash material only, so nothing breaks at runtime; it is just harder to read) (FR-5 / plan 4.2) — `fixed`
- [x] **Low** — `tests/fixtures/routing_evaluation/build_corpus.py` / `exact_delivery_claims` — the two new recall branches return `IMMEDIATE_PROHIBITIONS`, the same as the `else` fallback, so they are redundant (they were added deliberately by plan 7.1; cosmetic) (FR-6) — `fixed`
- [x] **Low** — duplicated helpers: `SummaryStoreCore._parse_timestamp` re-implements the private `_parse_utc_datetime` in `summary_search_hit.py`; `_coerce_recall_facts` is copied verbatim into `tests/routing_evaluation/fakes.py` and `yoda/mind/evaluation/live_fakes.py` (`coding_behavior.md` §2) — `fixed`
- [ ] **Info** — `SummaryStoreCore.deduplicate_and_sort_hits` has no production caller (cross-call deduplication happens on `RecalledSummaryItem` in `OutcomeCore._success_from_recall`). The helper is mandated by design Interfaces §1 and is tested, so it stays (FR-2) — `open`
- [x] **Info** — plan steps 1.1–8.2 list per-step `Commit:` lines, but no `TASK-009` commits exist; all changes are uncommitted on the epic branch. Commit before or during close-out (plan.md) — `fixed`

## Follow-ups

- Clean up the Low items above (template separator, redundant corpus branches, duplicated ISO parsing / `_coerce_recall_facts`) in a small polish pass or during close-out.
- Commit the task's work on `feat/EPIC-001-chat-context-management` (plan's per-step commit messages, or one squashed `feat(TASK-009): ...`).
- Carry over the design open question (`owner: follow-up`): `SummarizerCore.extract_skills` records `skills=[]` for post-EPIC-002 chunks, so the `skills` filter mostly gets relaxed. The skill spec already treats it as a soft filter.
- At close-out: sync the `epic.md#Behavioral delta` TASK-009 block into `doc/specs/conversation-memory.md` and flip it to `synced: yes` (owned by close-task).

## History

| Date | Verdict | Note |
|------|---------|------|
| 2026-11-30 | pass-with-follow-ups | All FR-1…FR-7 pass with named tests; IODA clean; `agent-grounded-outcomes.md` synced; pytest 831 passed; 3 Low + 2 Info open, none blocking |
