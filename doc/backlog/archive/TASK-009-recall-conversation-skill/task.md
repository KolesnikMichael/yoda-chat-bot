---
id: TASK-009
epic: EPIC-001
title: "recall conversation skill"
status: done
priority: medium
size: M
created: 2026-06-09
updated: 2026-11-30
tags:
  - chat-context
---

# TASK-009: recall conversation skill

## Description

Add the non-public agent skill and tool `recall_conversation` so Yoda can recall older evicted conversation summaries on demand without querying Chroma on ordinary chat turns. Embed the query via `EmbeddingProvider.embed`, run ANN retrieval in `VectorProvider.search` scoped strictly to the current chat's Chroma collection (`<collection_prefix><chat_id>`), apply optional conversation-period / topic / capability filters in `SummaryStoreCore`, and deliver code-verified chronological `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` blocks (or an explicit "no archived matches — rely only on current chat context" directive) through `OutcomeCore` and `DeliveryCore` (`GROUNDED DELIVERY`) without promoting retrieved summaries into `Conversation.messages` inline `summary` blocks.

## Context (as-built baseline)

- **Memory & Chroma layer (`TASK-008`, `TASK-013`):** `EmbeddingProvider.embed(text)` already exists (`yoda/mind/memory/embedding.py`). `VectorProvider` (`yoda/mind/memory/vector.py`) persists per-chat collections `<collection_prefix><chat_id>` lazily on first write and flattens metadata to `compressed_at` (`float`), `content_from_ts` (`str` ISO-8601), `content_to_ts` (`str` ISO-8601), `skills` (`str` comma-joined), and `topics` (`str` comma-joined). `participants` and `created_at` are not stored (`ADR-001`). `VectorProvider` has no `search` method yet.
- **Chroma `1.5.9` filter constraints:** `chromadb==1.5.9` (latest PyPI release) restricts `$gt`/`$gte`/`$lt`/`$lte` in `where` to numeric fields (ISO-8601 strings raise `ValueError`) and supports metadata `$contains` only as exact case-sensitive element lookup on non-empty array fields (not substring lookup on comma-joined strings). Per-chat summary collections are small (dozens to a few hundred records), so ANN ranking in `VectorProvider.search` + pure Python post-filtering in `SummaryStoreCore` avoids any Chroma schema migration while keeping `VectorProvider` free of `Core` imports.
- **Intent routing (`yoda/mind/cognition.py`):** `INTENT_CLASSIFICATION_PROMPT` sees only the current user text plus up to 4 recent visible turns and currently sends conversational questions to `"chat"`, so explicit requests to recall older discussions need an `agent_task` cue in `INTENT_CLASSIFICATION_PROMPT`.
- **Two-phase agent & grounded delivery (`EPIC-002` — `OutcomeCore`, `DeliveryCore`, `Mind._deliver_via_core`):** `Agent` does not see `Conversation.messages` inline summaries, whereas `Mind._reply_and_send` passes the full `Conversation.messages` (inline `[Summary · YYYY-MM-DD — YYYY-MM-DD]` blocks + live tail + `GROUNDED DELIVERY:` `task_result`). Current generic `DeliveryCore.build_instruction` (`ResultKind.INFORMATION`) forbids adding facts outside `source_text`, which would prevent Yoda from combining archived summaries with inline `[Summary · ...]` blocks or answering from inline chat context when Chroma returns 0 matches.
- **Evaluation harnesses:** `tests/routing_evaluation/harness.py` and `yoda/mind/evaluation/live_evaluation.py` validate `PRODUCTION_SKILLS_DIR` against registered tools on `Agent` construction and need `RecallConversationTool` registered alongside `yoda/yoda_chat_bot.py`.

## Epic

Part of [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] — read the epic (decomposition, Delivery profile) and its master design first for cross-task context.

## Master design

- [[backlog/EPIC-001-chat-context-management/chat_context_management#Recall path|chat_context_management#Recall path]]
- [[design/agent-grounded-outcomes|agent-grounded-outcomes]] (evidence-gated outcome & `GROUNDED DELIVERY` contract)
- [[design/agent-skill-selection|agent-skill-selection]] (required discriminative selection frontmatter)
- [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]] (recall reads derived summaries from Chroma only)
- [[design/decisions/ADR-001-users-isolation|ADR-001]] (chat-isolated collection; no `participants` filter)
- [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]] (code-derived recall evidence; no internal storage/tool names in user-visible claims)

## Scope boundary

**In scope:**
- `VectorProvider.search` (Chroma ANN query on `<collection_prefix><chat_id>`, returning `[]` without creating an empty collection when `_collection_exists(chat_id)` is false; `n_results=min(k, count)` when unfiltered, `n_results=count` when filters are active) + `StubVectorProvider.search` in `tests/fakes.py`
- Pure `SummaryStoreCore` filter and formatting helpers for ISO-8601 interval overlap (`from_ts` / `to_ts` against `[content_from_ts, content_to_ts]`), case-insensitive `topics` substring match, case-insensitive `skills` token match, and chronological `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` rendering
- `RecallConversationTool` (`name = "recall_conversation"`, `terminal = False`) injecting `EmbeddingProvider` and `VectorProvider` only, returning formatted search results to the executor and attaching code-derived recall evidence on `ToolResult`
- Skill spec `yoda/mind/agent/skills/specs/recall_conversation.md` (`public: false`, discriminative selection metadata, filter-relaxation retry workflow, valid `ExecutionDecision` JSON examples with `mode`)
- `OutcomeCore` + `DeliveryCore` recall outcome/claim support (plus sync of `doc/design/agent-grounded-outcomes.md`) so `GROUNDED DELIVERY` either delivers chronological `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` narratives positioned before inline `[Summary · ...]` blocks (allowing combination with current chat context) or signals `no_archived_matches` and instructs Yoda to rely strictly on current inline summaries and visible chat messages
- `CognitionCore` `INTENT_CLASSIFICATION_PROMPT` update so explicit requests to recall older discussions beyond the immediate visible exchange route to `"agent_task"`
- Wiring in `yoda/yoda_chat_bot.py`, `tests/routing_evaluation/harness.py`, and `yoda/mind/evaluation/live_evaluation.py`
- Unit and pipeline tests covering filtered/unfiltered Chroma search, chat isolation, non-terminal retry, `GROUNDED DELIVERY` timeline framing (both found and empty-archive fallback), and preservation of inline `summary` messages

**Out of scope:**
- Reading `MemoryProvider` (`Conversation.messages` inline summaries or `pending_vectorization` outbox) inside `RecallConversationTool`
- Promoting retrieved summaries into `Conversation.messages` as `kind="summary"`
- In-process LRU cache keyed by `summary_id`
- Changes to compression, summarizer, outbox flush, or Chroma persistence schema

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

The program's final stage. Settled decisions from exploration (2026-11-30):
- **Strictly Chroma-only tool:** `RecallConversationTool` queries only Chroma via `EmbeddingProvider` + `VectorProvider` (never `MemoryProvider`, avoiding entity mixing and duplicating inline summaries Yoda already sees). The `<= 1` maintenance-tick window while newly evicted summaries sit in `pending_vectorization` is explicitly accepted.
- **Private capability (`public: false`):** `recall_conversation.md` sets `public: false` — always included in Phase 1 skill selection, omitted from Yoda's `== CAPABILITIES ==` chat block (`doc/specs/agent-skills.md` unchanged).
- **Filter contract:** optional `from_ts` / `to_ts` (ISO-8601 date `YYYY-MM-DD` or timestamp overlapping `[content_from_ts, content_to_ts]`), `topics` (case-insensitive substring match), and `skills` (case-insensitive token match), plus `k: int = 5` (bounded, e.g. `1..20`). `participants` (`ADR-001`), `created_at`, and internal `compressed_at` are excluded from the tool schema.
- **Non-terminal execution + code-carried `GROUNDED DELIVERY` (`terminal = False`):** executor has a small iteration budget (e.g. `max_iterations: 4`) so it can relax soft filters (`topics` / narrow dates) if the first query returns 0 hits. Code-derived evidence from successful `recall_conversation` calls (deduplicated by `summary_id`, sorted chronologically by `content_from_ts`) drives `OutcomeCore` and `DeliveryCore`:
  - **When archived summaries are found:** `source_text` carries the dated `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` blocks; `GROUNDED DELIVERY` marks them as older than all inline `[Summary · ...]` blocks in the chat and authorizes combining them with inline summaries and recent chat messages along the timeline (without inventing unstated facts or leaking internal names per `ADR-004`). Keeping full recalled summaries in the `task_result` message preserves them for follow-up turns until the next compression.
  - **When 0 archived summaries match (including chats whose history is still entirely inline):** `GROUNDED DELIVERY` explicitly signals that no older archived summaries matched in long-term memory and instructs Yoda to rely strictly on the inline `[Summary · ...]` blocks and recent messages visible in the chat (or state naturally that he does not recall if absent there too).
- **Operator & persistence impact:** zero `settings.json` changes, zero CLI changes, zero Redis/Chroma migrations.
- **Specs & protocol docs:** external contract is owned by `EPIC-001` (`doc/backlog/EPIC-001-chat-context-management/epic.md#Behavioral delta` → `MODIFIED`/`ADDED` in `doc/specs/conversation-memory.md` at close); update `doc/design/agent-grounded-outcomes.md` for the recall outcome/delivery rules.
