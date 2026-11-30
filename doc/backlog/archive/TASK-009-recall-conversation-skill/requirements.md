---
id: TASK-009
doc: requirements
updated: 2026-11-30
---

# TASK-009: recall conversation skill — Requirements

← [[backlog/TASK-009-recall-conversation-skill/task|Back to task]]

## Context

In long-running chats, inline conversation compression bounds `Conversation.messages` to at most `mind.memory.chat_compression.max_summary_count` inline `summary` blocks (`[Summary · YYYY-MM-DD — YYYY-MM-DD]`), evicting older summaries in FIFO order through `pending_vectorization` into a per-chat Chroma collection (`<collection_prefix><chat_id>`, [[backlog/TASK-008-summary-store-and-outbox-flush/task|TASK-008]]). Once evicted, those older summaries are no longer visible in everyday chat context, yet querying the vector store on every user turn would add unnecessary latency, cost, and irrelevant historical noise.

This task completes [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] by adding on-demand recall through a private (`public: false`) agent skill and tool `recall_conversation`, backed by chat-scoped ANN retrieval in `VectorProvider.search`, pure post-filtering and chronological formatting in `SummaryStoreCore`, recall intent routing in `CognitionCore`, and timeline-aware evidence/claim handling in `OutcomeCore` and `DeliveryCore` (`GROUNDED DELIVERY`). Telegram users regain access to older evicted discussions in the same chat while ordinary turns stay fast and inline-only; operators incur zero new `settings.json` keys, CLI flags, or persistence migrations.

**Delivery horizon (`EPIC-001`):** horizontal epic member (`integration_boundary: epic`, `internal_compat: none`, `external_contract: migrate-on-merge`). No intermediate cross-task deploy shims are added; persisted Redis stash and Chroma record schemas from `TASK-001`..`TASK-008` and `TASK-013` remain unchanged.

## Behavioral delta

Owned by EPIC-001 — see [[backlog/EPIC-001-chat-context-management/epic#Behavioral delta|epic.md#Behavioral delta]].

## Task requirements

### FR-1: Chat-scoped ANN summary search in `VectorProvider`

`VectorProvider` MUST expose an async `search` method that runs ANN similarity search strictly against `<collection_prefix><chat_id>` and returns typed Data hit records without importing any `*Core` module.

**Acceptance criteria:**
- [ ] `VectorProvider.search` accepts `chat_id: int`, `query_embedding: list[float]`, `k: int = 5`, and a filter-mode flag (e.g. `fetch_all: bool = False`) — never a cross-chat filter or arbitrary collection name ([[design/decisions/ADR-001-users-isolation|ADR-001]]).
- [ ] When `_collection_exists(chat_id)` is `False`, `VectorProvider.search` returns `[]` without creating an empty Chroma collection on disk; when the collection exists with `0` records or `k <= 0`, it returns `[]` without calling `collection.query(..., n_results=0)`.
- [ ] On a non-empty collection, `VectorProvider.search` queries Chroma with `n_results = count` when candidate post-filtering is active and `n_results = min(k, count)` when unfiltered, preserving Chroma's ANN similarity ranking.
- [ ] Each returned Data record carries `summary_id`, `self.decrypt(document)`, `compressed_at`, `content_from_ts`, `content_to_ts`, and un-flattened `skills: list[str]` and `topics: list[str]` (`""` → `[]`).
- [ ] `StubVectorProvider` in `tests/fakes.py` implements matching per-chat `search` semantics (and `persist_summaries` metadata retention) for unit and pipeline tests.

### FR-2: Pure post-filtering, top-`k` selection, and chronological formatting in `SummaryStoreCore`

`SummaryStoreCore` MUST provide synchronous `@staticmethod` helpers (depending only on Data) to filter ANN-ranked summary candidates, slice the top `k` relevant matches, deduplicate across calls, and render chronological `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` blocks.

**Acceptance criteria:**
- [ ] Date/time range filtering checks interval overlap between `[from_ts, to_ts]` (each optional) and `[content_from_ts, content_to_ts]`, supporting both bare ISO dates (`YYYY-MM-DD`, normalized to inclusive UTC day start `00:00:00+00:00` for `from_ts` and day end `23:59:59.999999+00:00` for `to_ts`) and full ISO-8601 timestamps; records with missing/unparseable timestamps are excluded when a date bound is active.
- [ ] `topics` filtering (when non-empty) matches case-insensitively when any requested topic string is a substring of any stored topic tag on the record.
- [ ] `skills` filtering (when non-empty) matches case-insensitively when any requested capability/tool token equals a stored token in `record.skills`.
- [ ] Distinct active filter dimensions (`from_ts`/`to_ts`, `topics`, `skills`) combine with logical AND; after filtering ANN-ordered candidates, at most `k` hits (`filtered[:k]`) are retained before sorting those hits chronologically by `content_from_ts` ascending (with deterministic tie-breaking).
- [ ] Multi-call recall evidence deduplicates hits by `summary_id` and sorts chronologically by `content_from_ts` ascending, rendering each summary as `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]\n<document>` (distinct from inline `[Summary · YYYY-MM-DD — YYYY-MM-DD]`).

### FR-3: Stateless Chroma-only `RecallConversationTool` with code-derived evidence

Add `RecallConversationTool` (`name = "recall_conversation"`, `terminal = False`) under `yoda/mind/agent/tools/` that embeds the query via `EmbeddingProvider`, searches `VectorProvider`, applies `SummaryStoreCore` filtering/formatting, and attaches code-derived recall evidence to `ToolResult`.

**Acceptance criteria:**
- [ ] `RecallConversationTool` injects `EmbeddingProvider` and `VectorProvider` only — it does **not** inject or read `MemoryProvider` (`Conversation.messages` inline summaries or `pending_vectorization`).
- [ ] `parameters_schema` exposes `query: str` (required, non-blank after strip), `from_ts: str | None = None`, `to_ts: str | None = None`, `topics: list[str] | None = None`, `skills: list[str] | None = None`, and `k: int = 5` bounded to `1 <= k <= 20`; it excludes `chat_id`, `user_id`, `participants`, `created_at`, and `compressed_at`.
- [ ] `execute(call)` reads `chat_id` strictly from `call.metadata["chat_id"]`; missing `chat_id`, invalid parameters (blank `query`, out-of-range `k`, malformed ISO-8601 `from_ts`/`to_ts`, or `from_ts > to_ts`), or `EmbeddingProvider` / `VectorProvider` exceptions return `ToolResult(success=False, ...)` with no recall evidence.
- [ ] When execution succeeds with `>= 1` matches, `ToolResult(success=True, ...)` returns the formatted `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` text to the executor and attaches code-derived recall evidence carrying the matched summary records.
- [ ] When execution succeeds with `0` matches, `ToolResult(success=True, ...)` returns an explicit zero-matches tool output (so the executor can relax filters and retry or finish) and attaches code-derived empty-recall evidence proving the store was searched cleanly.

### FR-4: Non-public `recall_conversation` skill specification and recall intent routing

Add the declarative skill `yoda/mind/agent/skills/specs/recall_conversation.md` (`public: false`) and update `CognitionCore` `INTENT_CLASSIFICATION_PROMPT` so explicit requests to recall older conversation history route to `"agent_task"` while ordinary conversation stays on `"chat"`.

**Acceptance criteria:**
- [ ] `recall_conversation.md` sets `public: false`, `tools: [recall_conversation]`, a bounded `max_iterations` (`4`), and valid discriminative selection metadata (`purpose`, `when_to_use`, `do_not_use_when`, `selection_examples`) contrasting past-chat recall against `search_web`, `manage_user_data`, `manage_jobs`, and unsupported cross-chat/cross-user requests ([[design/agent-skill-selection|agent-skill-selection]], [[design/decisions/ADR-001-users-isolation|ADR-001]]).
- [ ] `SkillCatalog.load_catalog` includes `recall_conversation` for Phase 1 selection, while `SkillCatalog.public_summaries` excludes it so `Mind._build_capabilities_block` omits it from `== CAPABILITIES ==`.
- [ ] The workflow body instructs the executor to treat `topics` and narrow date bounds as soft filters, relax/drop them in a retry when an initial filtered query returns `0` matches, and emit valid `ExecutionDecision` JSON examples including `mode` (`"call_tools"` / `"finish"`).
- [ ] `INTENT_CLASSIFICATION_PROMPT` in `yoda/mind/cognition.py` directs explicit requests to recall, remember, or revisit earlier discussions/decisions not already present in the `Recent conversation` excerpt to `"agent_task"`, while keeping ordinary conversational turns and follow-ups to the immediate visible exchange on `"chat"`.

### FR-5: Timeline-aware recall outcome authorization and `GROUNDED DELIVERY` instructions

Extend `OutcomeCore`, `DeliveryCore`, `outcome_data` / `agent_data` (and `AgentSessionProvider` evidence round-trip), plus `doc/design/agent-grounded-outcomes.md`, so recall completion is evidence-gated and gives the chat model accurate timeline rules without mutating inline summaries.

**Acceptance criteria:**
- [ ] `OutcomeCore` maps `recall_conversation` to its capability-neutral operation/evidence; finishing without at least one successful `recall_conversation` evidence item (including when all tool calls failed) produces `SafeFailureCategory.TRANSIENT` (`try_later`) with no internal names ([[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]]).
- [ ] When `>= 1` archived summaries were matched across successful `recall_conversation` calls in the run, `OutcomeCore.success_from_finish` populates `ExecutionOutcome.summary` (`DeliveryPayload.source_text`) from the code-verified, `summary_id`-deduplicated, chronologically sorted `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` blocks rather than unverified free-form `final_answer` prose, and `DeliveryCore` emits rules/claims positioning those blocks chronologically **before** all inline `[Summary · ...]` blocks and authorizing combination with inline summaries and visible chat messages (while still forbidding invented facts, changed certainty, unproven side effects, uncreated jobs, and internal skill/tool/storage names).
- [ ] When successful `recall_conversation` call(s) in the run matched `0` archived summaries total, `OutcomeCore` and `DeliveryCore` emit an explicit `no_archived_matches` signal/instruction stating that no older archived summaries matched and directing Yoda to answer strictly from inline `[Summary · ...]` blocks and visible chat messages already in the conversation (or state naturally that he does not recall if absent there too).
- [ ] `AgentSessionProvider` serializes and restores recall `OutcomeEvidence` losslessly if an execution session ever suspends and resumes.
- [ ] `Mind._deliver_via_core` records the recall `GROUNDED DELIVERY:` instruction as a normal `kind="task_result"` message; `Conversation.messages` inline `kind="summary"` count, order, and content remain completely untouched.
- [ ] `doc/design/agent-grounded-outcomes.md` is updated to document the recall evidence and `GROUNDED DELIVERY` timeline/fallback contract.

### FR-6: Application wiring and routing evaluation harness parity

Register `RecallConversationTool` in production startup and both routing evaluation harnesses, and add synthetic corpus coverage so all catalog and corpus gates stay green.

**Acceptance criteria:**
- [ ] `yoda/yoda_chat_bot.py` constructs `RecallConversationTool(embedding_provider=embedding_provider, vector_provider=vector_provider)` and registers it in `Agent` `tools` with zero `SkillCatalog.validate_tools` warnings and zero changes to `settings.json` or CLI arguments.
- [ ] `tests/routing_evaluation/harness.py` and `yoda/mind/evaluation/live_evaluation.py` register `RecallConversationTool` in `_build_tools` using recorded / `FailOnCall` stubs so neither CI nor live routing evaluation touches real Chroma files or embedding network endpoints.
- [ ] `RecordedToolResult` (`yoda/mind/evaluation/data.py`) and `RecordedToolProvider` (`tests/routing_evaluation/fakes.py`, `yoda/mind/evaluation/live_fakes.py`) forward optional recall evidence onto `ToolResult`.
- [ ] `tests/fixtures/routing_evaluation/corpus-v1.json` (and `tests/fixtures/routing_evaluation/build_corpus.py`) includes synthetic `recall_conversation` routing case(s) with zero banned production identifiers (`telegram`, `openrouter`, `tavily`, `redis`, `chromadb`), satisfying `RoutingEvaluationCore.validate_corpus` (`discovered_skills <= referenced_skills`).

### FR-7: Unit and pipeline test coverage

Lock storage search, filtering, non-terminal retry, grounded delivery framing, chat isolation, and inline-summary preservation with deterministic automated tests.

**Acceptance criteria:**
- [ ] `tests/test_vector_provider.py` covers `VectorProvider.search` on ephemeral `tmp_path` Chroma: absent collection returns `[]` without creating a collection, empty collection returns `[]`, unfiltered `n_results = min(k, count)`, filtered `n_results = count`, strict `chat_id` collection isolation, and `decrypt` hook invocation.
- [ ] `tests/test_summary_store_core.py` covers ISO-8601 date (`YYYY-MM-DD`) and timestamp interval overlap, case-insensitive `topics` substring matching, case-insensitive `skills` token matching, ANN top-`k` slicing followed by chronological sorting, cross-call `summary_id` deduplication, and `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` formatting.
- [ ] Tool, `Agent`, `OutcomeCore`, `DeliveryCore`, `CognitionCore`, and `Mind` pipeline tests cover: ordinary `"chat"` turns never calling `EmbeddingProvider` or `VectorProvider.search`; non-terminal filter-relaxation retry (`0` hits → relaxed retry → matched hits); `GROUNDED DELIVERY` timeline framing alongside inline `[Summary · ...]` blocks; `no_archived_matches` fallback to inline context; safe `transient` failure on `EmbeddingProvider`/`VectorProvider` error; and unchanged inline `kind="summary"` messages in `Conversation.messages`.
- [ ] `.venv/bin/python -m pytest` passes from the project root with zero live network calls.

## Constraints & assumptions

- **Constraint (IODA):** `VectorProvider` (Provider) never imports `SummaryStoreCore` (Core); `SummaryStoreCore` (Core) is synchronous, `@staticmethod`, and depends only on Data; `OutcomeCore` and `DeliveryCore` remain independent synchronous Cores; `Mind` and `Agent` (Integrations) contain orchestration only.
- **Constraint (delivery horizons):** `EPIC-001` sets `internal_compat: none` (no intermediate cross-task shims) and `external_contract: migrate-on-merge` (zero changes to `settings.json`, CLI flags, Redis conversation stash schema, `InlineSummaryEnvelope`, `SummaryOutboxEntry`, or Chroma metadata keys/types).
- **Constraint (Chroma `1.5.9`):** `VectorProvider.search` performs vector ANN lookup without Chroma `where` range/`$contains` clauses on ISO-8601 strings or comma-joined metadata; all period, `topics`, and `skills` predicates execute in `SummaryStoreCore`.
- **Constraint (privacy & isolation — [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]], [[design/decisions/ADR-001-users-isolation|ADR-001]], [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]]):** Recall reads derived redacted narratives from `<collection_prefix><chat_id>` only, never accepts cross-chat or `participants` filters, logs any user query or summary text at `logger.debug` only, and never exposes internal skill, tool, schema, or storage names in user-visible delivery.
- **Assumption (internal — date-only bounds & filter validation):** Bare `YYYY-MM-DD` strings normalize to UTC start-of-day (`00:00:00+00:00`) for `from_ts` and end-of-day (`23:59:59.999999+00:00`) for `to_ts` (naive ISO-8601 timestamps assume UTC); malformed ISO-8601 strings or `from_ts > to_ts` fail tool validation (`ToolResult(success=False)`) rather than silently dropping filters.
- **Assumption (internal — multi-value list filters & top-`k` ordering):** Within `topics` or `skills`, multiple filter strings match with OR semantics while distinct filter dimensions (`from_ts`/`to_ts`, `topics`, `skills`) combine with AND; `SummaryStoreCore` slices the top `k` (`1..20`, default `5`) matching records in ANN relevance order and sorts those selected hits chronologically by `content_from_ts` ascending.
- **Assumption (internal — deterministic routing corpus gate):** Adding `recall_conversation.md` under `yoda/mind/agent/skills/specs/` includes synthetic routing evaluation fixture coverage in `tests/fixtures/routing_evaluation/corpus-v1.json` (and recall-evidence forwarding in `RecordedToolResult` / `RecordedToolProvider`) so `RoutingEvaluationCore.validate_corpus` stays green in CI.

## Out of scope

- Reading `MemoryProvider` (`Conversation.messages` inline summaries or `pending_vectorization` outbox) inside `RecallConversationTool` or tightening the Maintenance outbox flush interval (`<= 1` tick lag is accepted per [[backlog/EPIC-001-chat-context-management/chat_context_management#Recall during the flush window|chat_context_management#Recall during the flush window]]).
- Promoting retrieved summaries back into `Conversation.messages` as `kind="summary"`.
- In-process LRU cache keyed by `summary_id`.
- Changes to compression triggers, window selection, `SummarizerProvider` / `SummarizerCore`, `Maintenance.flush_summary_outbox`, `settings.json`, or Redis/Chroma persistence schemas.
