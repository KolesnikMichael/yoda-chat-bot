---
id: TASK-009
doc: plan
updated: 2026-11-30
last_step: 8.2
branch: 
---

# TASK-009: recall conversation skill — Implementation plan

← [[backlog/TASK-009-recall-conversation-skill/task|Back to task]] | [[backlog/TASK-009-recall-conversation-skill/requirements|Requirements]] | [[backlog/TASK-009-recall-conversation-skill/design|Design]]

## Context to load

- [[backlog/TASK-009-recall-conversation-skill/requirements|requirements]] — FR-1…FR-7
- [[backlog/TASK-009-recall-conversation-skill/design|design]] — Interfaces, Key decisions, System impact
- AGENTS.md, coding_behavior.md, yoda/mind/agent/AGENTS.md
- [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] — Delivery profile (`internal_compat: none`, `external_contract: migrate-on-merge`, branch `feat/EPIC-001-chat-context-management`)
- [[backlog/EPIC-001-chat-context-management/chat_context_management#Recall path|master design Recall path]]
- [[design/agent-grounded-outcomes|agent-grounded-outcomes]], [[design/agent-skill-selection|agent-skill-selection]]
- [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]], [[design/decisions/ADR-001-users-isolation|ADR-001]], [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]]
- Code: `yoda/mind/memory/vector.py`, `yoda/mind/memory/summary_store_core.py`, `yoda/mind/agent/data/outcome_data.py`, `yoda/mind/agent/data/agent_data.py`, `yoda/mind/agent/core/outcome_core.py`, `yoda/mind/agent/core/delivery_core.py`, `yoda/mind/agent/session_provider.py`, `yoda/mind/cognition.py`, `yoda/yoda_chat_bot.py`, `tests/fakes.py`

## Pre-flight

- [x] Working tree has no unrelated edits (`git status`; task/epic `*.md` docs are allowed)
- [x] On shared epic branch `feat/EPIC-001-chat-context-management` (`branch:` stays empty; create from `main` only if this machine has no epic branch yet)
- [x] Baseline tests green: `.venv/bin/python -m pytest`
- [x] No new `settings.json` keys, CLI flags, dependencies, or Redis/Chroma schema edits. `internal_compat: none` — add no cross-task shims
- [x] Settled internals (do not reopen): bare `YYYY-MM-DD` bounds are inclusive UTC day start/end and malformed bounds or `from_ts > to_ts` return `ToolResult(success=False)`; OR within `topics`/`skills`, AND across dimensions, then ANN top-`k` and chronological sort; capability-neutral `RECALL_HISTORY`, recall `ResultKind`s / `AllowedClaim`s, `recall_facts`, and `recalled_summaries`; date-label and sort helpers live on Data; corpus `1.2.0` with EN matched and RU `no_archived_matches` cases. Sources: requirements `Constraints & assumptions`, design `Decisions made` and Interfaces

## Stages

### Stage 1: Recall Data contracts

**Goal:** Shared hit DTO, recall enums, and evidence fields exist without changing non-recall behavior.

- [x] **1.1** Archived-summary Data helpers
  - Files: `yoda/mind/memory/data/summary_search_hit.py`, `tests/test_summary_store_core.py`
  - Action: Add Data `SummarySearchHit` plus `format_summary_date_label`, `summary_chronological_sort_key`, and `format_archived_summary_block` per [[backlog/TASK-009-recall-conversation-skill/design#Interfaces|Interfaces]] §1. No Core or Provider imports. Write the failing helper tests first.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_summary_store_core.py -k "format_summary_date_label or summary_chronological_sort_key or format_archived_summary_block"`
  - Commit: `feat(TASK-009): 1.1 archived summary data helpers`

- [x] **1.2** Recall outcome and tool-result Data
  - Files: `yoda/mind/agent/data/outcome_data.py`, `yoda/mind/agent/data/agent_data.py`, `yoda/mind/evaluation/data.py`, `tests/test_outcome_core.py`
  - Action: Add `UserOperation.RECALL_HISTORY`, both recall `ResultKind`s, the four recall `AllowedClaim`s, `RecalledSummaryItem`, `RecallResultFacts`, `OutcomeEvidence.recalled_summaries`, and `ToolResult.recall_facts` per [[backlog/TASK-009-recall-conversation-skill/design#Decision 3: Capability-neutral UserOperation.RECALL_HISTORY and split recall ResultKinds (ARCHIVED_SUMMARIES vs NO_ARCHIVED_MATCHES)|Decision 3]] and Interfaces §2. Add optional `RecordedToolResult.recall_facts` defaulting to `None` so current corpus JSON still loads. Non-recall evidence keeps `recalled_summaries is None`.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_outcome_core.py -k "recall_facts or recalled_summaries" tests/test_routing_corpus.py::test_corpus_fixture_loads`
  - Commit: `feat(TASK-009): 1.2 recall evidence data contracts`

**Checkpoint Stage 1:** `.venv/bin/python -m pytest`

### Stage 2: SummaryStoreCore post-filter

**Goal:** Period, topic, and skill selection stay in synchronous Core code.

- [x] **2.1** Filter, top-k slice, dedupe, and formatting
  - Files: `yoda/mind/memory/summary_store_core.py`, `tests/test_summary_store_core.py`
  - Action: Add `@staticmethod` `parse_period_bounds`, `has_active_filters`, `filter_and_select_hits`, `deduplicate_and_sort_hits`, `format_archived_summary`, and `format_archived_summaries`, depending only on the Data helpers from step 1.1. Follow [[backlog/TASK-009-recall-conversation-skill/design#Decision 1: ANN retrieval in VectorProvider.search + pure post-filtering in SummaryStoreCore|Decision 1]] and the UTC / OR-AND / top-k rules in Interfaces §1. Do not import `VectorProvider` or `OutcomeCore`.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_summary_store_core.py -k "parse_period_bounds or filter_and_select or deduplicate_archived or format_archived_summaries"`
  - Commit: `feat(TASK-009): 2.1 summary post-filter and formatting`

**Checkpoint Stage 2:** `.venv/bin/python -m pytest`

### Stage 3: Chat-scoped ANN search

**Goal:** Provider search and the test stub return ranked hits and do not create empty collections.

- [x] **3.1** Vector search and stub
  - Files: `yoda/mind/memory/vector.py`, `tests/fakes.py`, `tests/test_vector_provider.py`
  - Action: Add Provider `search(chat_id, query_embedding, k, *, fetch_all)` per Interfaces §1 and Decision 1 (absent collection and `k <= 0` return `[]` without creating a collection; empty collections skip `n_results=0`; unfiltered vs filtered `n_results`; decrypt and CSV un-flatten into `SummarySearchHit`). Extend `StubVectorProvider` so `persist_summaries` keeps `ChromaSummaryRecord` metadata for L2 `search` and `search_error`, while `list_stored_records` still accepts the `StoredSummaryRecord` buckets maintenance tests already insert.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_vector_provider.py tests/test_maintenance.py -k "vector_provider_search or stub_vector_provider_search or reconcile_chroma or flush_summary_outbox"`
  - Commit: `feat(TASK-009): 3.1 chat-scoped summary search`

**Checkpoint Stage 3:** `.venv/bin/python -m pytest`

### Stage 4: Outcome, delivery, and session

**Goal:** Finish emits code-verified recall outcomes; sessions round-trip the evidence.

- [x] **4.1** OutcomeCore recall aggregation
  - Files: `yoda/mind/agent/core/outcome_core.py`, `tests/test_outcome_core.py`
  - Action: Map `recall_conversation` to `UserOperation.RECALL_HISTORY` and build `OutcomeEvidence` from `RecallResultFacts` per Interfaces §2 and [[backlog/TASK-009-recall-conversation-skill/design#Decision 2: Code-derived RecallResultFacts and cross-call deduplication in OutcomeCore.success_from_finish|Decision 2]]. Deduplicate by `summary_id`, sort with `summary_chronological_sort_key`, and emit `ARCHIVED_SUMMARIES`, `NO_ARCHIVED_MATCHES`, or `TRANSIENT` when no relevant evidence exists. Do not import `SummaryStoreCore`.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_outcome_core.py -k "recall_history or archived_summaries or no_archived_matches"`
  - Commit: `feat(TASK-009): 4.1 recall outcome aggregation`

- [x] **4.2** Delivery rules and protocol doc
  - Files: `yoda/mind/agent/core/delivery_core.py`, `doc/design/agent-grounded-outcomes.md`, `tests/test_delivery_core.py`
  - Action: Add the two recall payload branches before the generic success branch, the matching `build_instruction` rules, and `GROUNDED_DELIVERY_RULES_TEMPLATE` hash material from Interfaces §2. Keep every non-recall instruction string verbatim. Update `agent-grounded-outcomes.md` Evidence gating and Delivery for the timeline and `no_archived_matches` contract, with no internal skill, tool, or storage names in those rules.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_delivery_core.py tests/test_prompt_identity.py`
  - Commit: `feat(TASK-009): 4.2 recall grounded delivery rules`

- [x] **4.3** Session recall evidence round-trip
  - Files: `yoda/mind/agent/session_provider.py`, `tests/test_agent_session.py`
  - Action: Decode `recalled_summaries` into `tuple[RecalledSummaryItem, ...]` in `_decode_outcome_evidence`, defaulting to `None` for legacy and non-recall items, per Interfaces §2. Add a save/load round-trip. Do not change the Redis key layout.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_agent_session.py -k "recalled_summaries or outcome_evidence"`
  - Commit: `feat(TASK-009): 4.3 recall evidence session round-trip`

**Checkpoint Stage 4:** `.venv/bin/python -m pytest`

### Stage 5: RecallConversationTool

**Goal:** The Chroma-only tool validates arguments and attaches recall facts.

- [x] **5.1** Tool execution
  - Files: `yoda/mind/agent/tools/recall_conversation_tool.py`, `tests/test_recall_conversation_tool.py`
  - Action: Add `RecallConversationTool` (`terminal=False`) injecting `EmbeddingProvider` and `VectorProvider` only, per Interfaces §3 and [[backlog/TASK-009-recall-conversation-skill/design#Decision 4: Chroma-only non-terminal tool (max_iterations: 4) with soft-filter relaxation|Decision 4]]. Validate `chat_id`, non-blank `query`, `k`, and period bounds before `embed`. Success attaches `RecallResultFacts`; validation and provider errors return `success=False` with no facts. Log query text only at `logger.debug`. Tests use `StubEmbeddingProvider` and `StubVectorProvider`.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_recall_conversation_tool.py`
  - Commit: `feat(TASK-009): 5.1 recall conversation tool`

**Checkpoint Stage 5:** `.venv/bin/python -m pytest`

### Stage 6: Recall intent cue

**Goal:** Explicit recall of earlier discussions routes to `agent_task`; ordinary chat stays `chat`.

- [x] **6.1** Intent prompt
  - Files: `yoda/mind/cognition.py`, `tests/test_cognition_intent.py`
  - Action: Extend `INTENT_CLASSIFICATION_PROMPT` so an explicit request to recall discussions absent from `Recent conversation` is `agent_task`, while ordinary turns and immediate follow-ups stay `chat`, per Interfaces §3. Do not change the intent JSON shape.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_cognition_intent.py -k "recall or build_intent_messages_structure"`
  - Commit: `feat(TASK-009): 6.1 recall intent routing cue`

**Checkpoint Stage 6:** `.venv/bin/python -m pytest`

### Stage 7: Skill, wiring, and routing corpus

**Goal:** The private skill, tool registration, and corpus `1.2.0` land in one commit so catalog and corpus gates stay green.

- [x] **7.1** Register skill and synthetic corpus
  - Files: `yoda/mind/agent/skills/specs/recall_conversation.md`, `yoda/yoda_chat_bot.py`, `yoda/mind/evaluation/live_fakes.py`, `yoda/mind/evaluation/live_evaluation.py`, `tests/routing_evaluation/fakes.py`, `tests/routing_evaluation/harness.py`, `tests/fixtures/routing_evaluation/build_corpus.py`, `tests/fixtures/routing_evaluation/corpus-v1.json`, `tests/test_routing_corpus.py`, `tests/test_skill_catalog.py`
  - Action: Add private `recall_conversation.md` and register `RecallConversationTool` in startup (real providers), the CI harness (no-op embed/search), and live eval (`embeddings_stub()` plus `chroma_stub()`) per Interfaces §3 and Decision 4; forward `recall_facts` from both `RecordedToolProvider`s. In the same commit add `en-skill-recall_conversation` (matched `archived_summaries`, fixture includes `recall_facts`) and `ru-skill-recall_conversation` (`no_archived_matches`), give those allowed-claim pairs an explicit `exact_delivery_claims` branch (`uncreated_job` plus base prohibitions), bump `corpus_version` to `1.2.0`, and regenerate with `.venv/bin/python tests/fixtures/routing_evaluation/build_corpus.py`. Keep the skill file and corpus together so `test_corpus_covers_all_discovered_skills` stays green, and keep banned production identifiers out of the fixture.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_skill_catalog.py tests/test_routing_corpus.py tests/test_routing_evaluation.py tests/test_live_routing_evaluation.py`
  - Commit: `feat(TASK-009): 7.1 recall skill wiring and corpus 1.2.0`

**Checkpoint Stage 7:** `.venv/bin/python -m pytest`

### Stage 8: Agent retry and Mind pipeline

**Goal:** Non-terminal retry, chat-turn isolation, and inline-summary preservation pass through Mind.

- [x] **8.1** Non-terminal retry and provider failure
  - Files: `tests/test_agent.py`
  - Action: Script an Agent run on production `recall_conversation`: a filtered call with zero hits, a relaxed retry with matches, and a provider error that finishes `TRANSIENT`, per Decision 4. Use `StubEmbeddingProvider` and `StubVectorProvider`. Do not change `Agent` control flow.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_agent.py -k "recall_conversation"`
  - Commit: `test(TASK-009): 8.1 recall retry and transient failure`

- [x] **8.2** Mind delivery and inline summaries
  - Files: `tests/test_mind_agent_pipeline.py`
  - Action: Assert ordinary `chat` turns never call `EmbeddingProvider.embed` or `VectorProvider.search`, a recall success stores a `kind="task_result"` timeline `GROUNDED DELIVERY` instruction without changing inline `kind="summary"` messages, and `no_archived_matches` directs the reply to current chat context. Cover this through existing `Mind._deliver_via_core`; do not edit `mind.py`.
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_mind_agent_pipeline.py -k "recall or chat_intent"`
  - Commit: `test(TASK-009): 8.2 recall delivery pipeline`

**Checkpoint Stage 8:** `.venv/bin/python -m pytest`

## FR coverage

| FR | Steps | Tests / check |
|----|-------|---------------|
| FR-1 | 1.1, 3.1 | `tests/test_vector_provider.py` search/stub; absent collection creates nothing |
| FR-2 | 1.1, 2.1 | `tests/test_summary_store_core.py` bounds, topics, skills, top-k, dedupe, archived blocks |
| FR-3 | 1.2, 5.1, 8.1 | `tests/test_recall_conversation_tool.py`; `tests/test_agent.py -k recall_conversation` |
| FR-4 | 6.1, 7.1 | `tests/test_cognition_intent.py`; `tests/test_skill_catalog.py` public exclusion |
| FR-5 | 4.1, 4.2, 4.3, 8.2 | `tests/test_outcome_core.py`, `tests/test_delivery_core.py`, `tests/test_agent_session.py`, `tests/test_mind_agent_pipeline.py`; `doc/design/agent-grounded-outcomes.md` |
| FR-6 | 1.2, 7.1 | `tests/test_routing_corpus.py` (`1.2.0`, discovered skills); `tests/test_routing_evaluation.py`; live harness registration |
| FR-7 | 1.1–8.2 | Stage checkpoints and `.venv/bin/python -m pytest` with no live network |

## Rollback & risks

- Code-only: `git revert`.
- Redis stash and Chroma metadata schemas stay unchanged, so revert needs no data migration. `search` must not create a collection when none exists; if a local run did, remove only that empty chat collection under `data/chroma/`.
- `internal_compat: none`: do not add mid-epic shims.

## Definition of Done

- [x] All plan steps checked
- [x] All FR acceptance criteria covered by tests and passing
- [x] Full suite green: `.venv/bin/python -m pytest`
- [x] IODA + coding guidelines (AGENTS.md) respected
- [x] `doc/design/agent-grounded-outcomes.md` documents recall evidence and the timeline / `no_archived_matches` delivery contract (step 4.2)
