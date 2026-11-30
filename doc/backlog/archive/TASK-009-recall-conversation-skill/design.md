---
id: TASK-009
doc: design
updated: 2026-11-30
plan_needed: yes
---

# TASK-009: recall conversation skill — Design

← [[backlog/TASK-009-recall-conversation-skill/task|Back to task]] | [[backlog/TASK-009-recall-conversation-skill/requirements|Requirements]]

## Solution overview

Implement on-demand archived-summary recall ([[backlog/EPIC-001-chat-context-management/chat_context_management#Recall path|chat_context_management#Recall path]], [[backlog/TASK-009-recall-conversation-skill/requirements|requirements]]) by adding chat-scoped ANN retrieval in `VectorProvider.search` (`<collection_prefix><chat_id>`), pure Python post-filtering and chronological `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` rendering in `SummaryStoreCore`, a stateless Chroma-only `RecallConversationTool` (`terminal = False`), a private (`public: false`) `recall_conversation` skill spec (`max_iterations: 4`), a recall routing cue in `CognitionCore`, and timeline-aware evidence/delivery contracts in `OutcomeCore` and `DeliveryCore`. Because `chromadb==1.5.9` rejects `$gt`/`$gte`/`$lt`/`$lte` on ISO-8601 strings and substring `$contains` on comma-joined metadata, `VectorProvider.search` performs pure vector ANN lookup (`n_results = min(k, count)` unfiltered, `n_results = count` when filters are active) without importing any `*Core` module, while `SummaryStoreCore` evaluates period overlap, `topics`, and `skills` predicates on typed `SummarySearchHit` DTOs. Successful tool runs attach code-derived `RecallResultFacts` so `OutcomeCore.success_from_finish` replaces unverified executor `final_answer` prose with `summary_id`-deduplicated, chronologically sorted `[Archived summary · ...]` blocks (or emits `ResultKind.NO_ARCHIVED_MATCHES`), and `DeliveryCore` instructs Yoda either to combine those pre-inline archived blocks with inline `[Summary · ...]` blocks and recent dialogue or to answer strictly from current chat context without mutating `Conversation.messages` inline summaries.

## Architecture

```mermaid
flowchart LR
    Cog["CognitionCore / CognitionProvider"] -->|"intent=agent_task"| Mind["Mind (Integration)"]
    Mind -->|"run()"| Agent["Agent (Integration)"]
    Agent -->|"ToolCall(metadata.chat_id)"| Tool["RecallConversationTool (Tool port)"]
    Tool -->|"embed(query)"| Emb["EmbeddingProvider (Provider)"]
    Tool -->|"search(chat_id, vec, k, fetch_all)"| Vec["VectorProvider (Provider)"]
    Tool -->|"filter + top-k + format"| SSC["SummaryStoreCore (Core)"]
    Tool -->|"ToolResult(recall_facts)"| Agent
    Agent <-->|"OutcomeEvidence"| Sess["AgentSessionProvider (Provider)"]
    Agent -->|"evidence_from_results / success_from_finish"| OC["OutcomeCore (Core)"]
    OC -->|"ExecutionOutcome"| Mind
    Mind -->|"build_payload / build_instruction"| DC["DeliveryCore (Core)"]
    DC -->|"GROUNDED DELIVERY (task_result)"| Mind
```

| Component | IODA | Responsibility & dependency boundary |
|-----------|------|--------------------------------------|
| `SummarySearchHit` (`yoda/mind/memory/data/summary_search_hit.py`) | Data | Immutable Chroma search hit DTO + pure date-label / `[Archived summary · ...]` / chronological sort-key helpers; zero functional deps |
| `VectorProvider` (`yoda/mind/memory/vector.py`) | Provider | Per-chat `<collection_prefix><chat_id>` ANN query, `decrypt` hook, CSV metadata un-flattening; depends only on Data + `chromadb` |
| `SummaryStoreCore` (`yoda/mind/memory/summary_store_core.py`) | Core | Sync `@staticmethod` ISO-8601 bound parsing, interval overlap, `topics`/`skills` predicates, ANN top-`k` slice, deduplication, and formatting; depends only on Data |
| `RecallConversationTool` (`yoda/mind/agent/tools/recall_conversation_tool.py`) | Tool port | Stateless tool injecting `EmbeddingProvider` + `VectorProvider` only (never `MemoryProvider`); validates args/metadata, invokes `SummaryStoreCore`, attaches `RecallResultFacts` |
| `RecalledSummaryItem`, `RecallResultFacts`, `OutcomeEvidence`, `ExecutionOutcome`, `DeliveryPayload` | Data | Capability-neutral recall operation, result kinds, claim tokens, and typed recall evidence items |
| `OutcomeCore` (`yoda/mind/agent/core/outcome_core.py`) | Core | Maps `RecallResultFacts` → `OutcomeEvidence`; aggregates, deduplicates, and chronologically orders recalled blocks on `finish` (or emits `NO_ARCHIVED_MATCHES` / `TRANSIENT` failure); depends only on Data |
| `DeliveryCore` (`yoda/mind/agent/core/delivery_core.py`) | Core | Emits timeline-positioning claims/rules for recalled blocks and inline-only fallback rules for `NO_ARCHIVED_MATCHES`; depends only on Data |
| `AgentSessionProvider` (`yoda/mind/agent/session_provider.py`) | Provider | Persists/restores `OutcomeEvidence.recalled_summaries` across `ask_user` suspend/resume |
| `CognitionCore` (`yoda/mind/cognition.py`) | Core | Routes explicit recall of earlier non-visible discussions to `"agent_task"` while keeping everyday turns on `"chat"` |

## Key decisions

### Decision 1: ANN retrieval in `VectorProvider.search` + pure post-filtering in `SummaryStoreCore`

**Context:** `chromadb==1.5.9` restricts `$gt`/`$gte`/`$lt`/`$lte` to numeric metadata (ISO-8601 strings raise `ValueError`) and restricts `$contains` to array elements rather than comma-joined strings (`FR-1`, `FR-2`).
**Options:**
- (A) Migrate Chroma metadata to epoch floats / array schemas and build Chroma `where` clauses inside `VectorProvider`.
- (B) Keep existing Chroma schema; query ANN candidates in `VectorProvider.search` (`n_results = min(k, count)` when unfiltered, `n_results = count` when `fetch_all=True`) and evaluate period, `topics`, and `skills` predicates in `SummaryStoreCore`.
**Choice:** (B), because per-chat summary collections hold dozens to a few hundred records, avoiding any external Chroma schema migration (`external_contract: migrate-on-merge`) and keeping `VectorProvider` completely free of `*Core` imports. (ADR candidate: no)
**FR:** FR-1, FR-2

### Decision 2: Code-derived `RecallResultFacts` and cross-call deduplication in `OutcomeCore.success_from_finish`

**Context:** `recall_conversation` is non-terminal (`terminal = False`) so the executor can relax soft filters and retry, yet `DeliveryPayload.source_text` must carry code-verified chronological `[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` narratives rather than free-form model `final_answer` prose, and `OutcomeCore` must not import `SummaryStoreCore` (`FR-2`, `FR-3`, `FR-5`, [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]]).
**Options:**
- (A) Trust executor `final_answer` prose whenever any `recall_conversation` call succeeded.
- (B) Have `OutcomeCore` import `SummaryStoreCore` to re-render `SummarySearchHit` objects at finish time.
- (C) Attach `RecallResultFacts(matches: tuple[RecalledSummaryItem, ...])` to successful `ToolResult`s (and `RecordedToolResult` fixtures), store `recalled_summaries` on `OutcomeEvidence`, and have `OutcomeCore.success_from_finish` deduplicate `RecalledSummaryItem`s by `summary_id` across all successful recall calls in the run, sort chronologically via a shared Data sort-key helper, and join `rendered_block`s into `ExecutionOutcome.summary`.
**Choice:** (C), because it enforces `ADR-004` (model prose cannot fabricate or alter recalled dates/narratives), preserves hits from earlier calls even if a later retry returns 0 hits, and keeps `SummaryStoreCore` and `OutcomeCore` 100% decoupled through Data. (ADR candidate: no)
**FR:** FR-2, FR-3, FR-5, FR-6

### Decision 3: Capability-neutral `UserOperation.RECALL_HISTORY` and split recall `ResultKind`s (`ARCHIVED_SUMMARIES` vs `NO_ARCHIVED_MATCHES`)

**Context:** `DeliveryCore.build_instruction` embeds `operation=<value>` and `facts` in the `GROUNDED DELIVERY:` system prompt (`FR-5`, [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]]), and generic `ResultKind.INFORMATION` forbids using context outside `source_text` (`task.md`).
**Options:**
- (A) Reuse `UserOperation.RETRIEVE_INFORMATION` + `ResultKind.INFORMATION` and encode timeline instructions inside `source_text`.
- (B) Add `UserOperation.RECALL_CONVERSATION = "recall_conversation"`.
- (C) Add capability-neutral `UserOperation.RECALL_HISTORY = "recall_history"` plus `ResultKind.ARCHIVED_SUMMARIES = "archived_summaries"` and `ResultKind.NO_ARCHIVED_MATCHES = "no_archived_matches"`, with dedicated `AllowedClaim` tokens and code-owned `DeliveryCore.build_instruction` branches outside `<delivery_data trust="untrusted">`.
**Choice:** (C). Option (A) mixes trusted control rules into untrusted data (`ADR-003`) and conflicts with `Information` delivery rules; Option (B) leaks the internal skill/tool identifier `recall_conversation` into `DeliveryCore.build_instruction`. Option (C) keeps control-plane rules code-owned, avoids every skill/tool/storage identifier, and cleanly separates pre-inline timeline synthesis from empty-archive inline fallback. (ADR candidate: no — updates `doc/design/agent-grounded-outcomes.md`)
**FR:** FR-5

### Decision 4: Chroma-only non-terminal tool (`max_iterations: 4`) with soft-filter relaxation

**Context:** Evicted summaries in Chroma are disjoint from inline `Conversation.messages` summaries (`FR-3`, `FR-4`).
**Options:**
- (A) Inject `MemoryProvider` into `RecallConversationTool` to search inline summaries + `pending_vectorization` alongside Chroma.
- (B) Inject `EmbeddingProvider` + `VectorProvider` only; configure `recall_conversation.md` with `public: false`, `max_iterations: 4`, and explicit instructions to treat `topics`, `skills`, and narrow date bounds as soft filters to relax on 0 matches.
**Choice:** (B), preventing duplicate inline summaries in `Conversation.messages` and keeping memory-cache ownership isolated while giving the executor bounded retry room when LLM-generated topic tags or narrow date windows miss relevant summaries. (ADR candidate: no)
**FR:** FR-3, FR-4

## Interfaces

### 1. Memory Data & Search (`FR-1`, `FR-2`)

**`yoda/mind/memory/data/summary_search_hit.py` (Data):**

```python
def format_summary_date_label(iso_ts: str) -> str:
    """Normalize ISO-8601 ('Z' / space separator) to 'YYYY-MM-DD', or '?' when empty."""

def summary_chronological_sort_key(
    content_from_ts: str,
    content_to_ts: str,
    summary_id: str,
    compressed_at: float = 0.0,
) -> tuple[int, float, str, float, str]:
    """(0, utc_epoch, content_to_ts, compressed_at, summary_id) when content_from_ts parses;
    (1, inf, content_from_ts, compressed_at, summary_id) when empty/unparseable."""

def format_archived_summary_block(
    content_from_ts: str,
    content_to_ts: str,
    document: str,
) -> str:
    """Return '[Archived summary · YYYY-MM-DD — YYYY-MM-DD]\\n<document>'."""

@dataclass(frozen=True)
class SummarySearchHit:
    summary_id: str
    document: str
    compressed_at: float
    content_from_ts: str
    content_to_ts: str
    skills: list[str]
    topics: list[str]
```

**`VectorProvider.search` (`yoda/mind/memory/vector.py`, Provider):**

```python
async def search(
    self,
    chat_id: int,
    query_embedding: list[float],
    k: int = 5,
    *,
    fetch_all: bool = False,
) -> list[SummarySearchHit]: ...
```

- **Invariants:** Scoped strictly to `self.collection_name(chat_id)` (`<collection_prefix><chat_id>`). Returns `[]` without calling `_get_collection` (creating no directory/SQLite entry for that collection) when `k <= 0` or `not self._collection_exists(chat_id)`. When `collection.count() == 0`, returns `[]` without calling `collection.query(..., n_results=0)`. Otherwise queries `collection.query(query_embeddings=[query_embedding], n_results=count if fetch_all else min(k, count), include=["documents", "metadatas"])`, decrypts each document via `self.decrypt(...)`, and un-flattens comma-joined `skills` / `topics` (`""` → `[]`) in Chroma's ANN rank order.
- **`StubVectorProvider` (`tests/fakes.py`):** Retains full `ChromaSummaryRecord` metadata on `persist_summaries`, supports optional `search_error: Exception | None = None`, and implements `search` with L2 squared-distance ranking (`sum((a - b) ** 2 ...)`) without mutating `self.records` when `chat_id` is absent.

**`SummaryStoreCore` (`yoda/mind/memory/summary_store_core.py`, Core):**

```python
class SummaryStoreCore:
    @staticmethod
    def parse_period_bounds(
        from_ts: str | None = None,
        to_ts: str | None = None,
    ) -> tuple[dtm.datetime | None, dtm.datetime | None]:
        """Bare YYYY-MM-DD -> 00:00:00+00:00 (from_ts) / 23:59:59.999999+00:00 (to_ts);
        naive ISO-8601 assumes UTC; raises ValueError on malformed input or from_ts > to_ts."""

    @staticmethod
    def has_active_filters(
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
        topics: list[str] | None = None,
        skills: list[str] | None = None,
    ) -> bool: ...

    @staticmethod
    def filter_and_select_hits(
        candidates: Sequence[SummarySearchHit],
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
        topics: list[str] | None = None,
        skills: list[str] | None = None,
        k: int = 5,
    ) -> list[SummarySearchHit]:
        """AND across active dimensions; OR within topics (case-insensitive substring)
        and skills (case-insensitive exact token); closed-interval overlap on
        [content_from_ts, content_to_ts] (excluding missing/unparseable record bounds
        when a date filter is active); slice filtered[:k] in ANN order, then sort
        chronologically ascending via summary_chronological_sort_key."""

    @staticmethod
    def deduplicate_and_sort_hits(
        hits: Sequence[SummarySearchHit],
    ) -> list[SummarySearchHit]: ...

    @staticmethod
    def format_archived_summary(hit: SummarySearchHit) -> str: ...

    @staticmethod
    def format_archived_summaries(hits: Sequence[SummarySearchHit]) -> str:
        """Join formatted blocks with '\\n\\n'."""
```

### 2. Outcome, Delivery & Session Contracts (`FR-3`, `FR-5`, `FR-6`)

**`yoda/mind/agent/data/outcome_data.py` & `yoda/mind/agent/data/agent_data.py` (Data):**

```python
class UserOperation(StrEnum):
    ...
    RECALL_HISTORY = "recall_history"

class ResultKind(StrEnum):
    ...
    ARCHIVED_SUMMARIES = "archived_summaries"
    NO_ARCHIVED_MATCHES = "no_archived_matches"

class AllowedClaim(StrEnum):
    ...
    ARCHIVED_HISTORY_RECALLED = "archived_history_recalled"
    COMBINE_WITH_CHAT_CONTEXT = "combine_with_chat_context"
    NO_ARCHIVED_MATCHES = "no_archived_matches"
    ANSWER_FROM_CHAT_CONTEXT = "answer_from_chat_context"

@dataclass(frozen=True)
class RecalledSummaryItem:
    summary_id: str
    content_from_ts: str
    content_to_ts: str
    rendered_block: str

@dataclass(frozen=True)
class RecallResultFacts:
    matches: tuple[RecalledSummaryItem, ...] = ()
```

- **`ToolResult` (`agent_data.py`):** Adds `recall_facts: RecallResultFacts | None = None`. `__post_init__` raises `ValueError` if `recall_facts is not None and not self.success`.
- **`OutcomeEvidence` (`outcome_data.py`):** Adds `recalled_summaries: tuple[RecalledSummaryItem, ...] | None = None`. `__post_init__` validates that `recalled_summaries` is only non-`None` when `result_kind in (ResultKind.ARCHIVED_SUMMARIES, ResultKind.NO_ARCHIVED_MATCHES)` (and `operation is UserOperation.RECALL_HISTORY`), and remains `None` on all non-recall evidence.
- **`AgentSessionProvider` (`session_provider.py`):** `save` already serializes `asdict(item)`; `_decode_outcome_evidence` decodes `raw.get("recalled_summaries")` into `tuple(RecalledSummaryItem(**entry) for entry in raw_recalled)` when not `None` (defaulting to `None` on legacy/non-recall items).
- **`OutcomeCore` (`outcome_core.py`):**
  - `_SKILL_OPERATION["recall_conversation"] = UserOperation.RECALL_HISTORY`.
  - `evidence_from_results`: when `result.success` and `result.recall_facts is not None`, appends `OutcomeEvidence(operation=UserOperation.RECALL_HISTORY, result_kind=ResultKind.ARCHIVED_SUMMARIES if result.recall_facts.matches else ResultKind.NO_ARCHIVED_MATCHES, terminal=False, recalled_summaries=result.recall_facts.matches)`. (Fallback in `_TOOL_EVIDENCE` if `recall_facts` omitted: `(UserOperation.RECALL_HISTORY, ResultKind.NO_ARCHIVED_MATCHES, False)` with `recalled_summaries=()`.)
  - `success_from_finish`: when `operation is UserOperation.RECALL_HISTORY`:
    - If `relevant` is empty → `OutcomeCore.failure(UserOperation.RECALL_HISTORY, SafeFailureCategory.TRANSIENT)`.
    - Collects all `RecalledSummaryItem` across `relevant`, deduplicates by `summary_id` (first seen wins), sorts ascending by `summary_chronological_sort_key(item.content_from_ts, item.content_to_ts, item.summary_id)`.
    - If `>= 1` unique items: returns `ExecutionOutcome(operation=UserOperation.RECALL_HISTORY, status=OutcomeStatus.SUCCESS, summary="\n\n".join(i.rendered_block for i in merged), result_kind=ResultKind.ARCHIVED_SUMMARIES)` (ignoring unverified `final_answer` prose).
    - If `0` unique items: returns `ExecutionOutcome(operation=UserOperation.RECALL_HISTORY, status=OutcomeStatus.SUCCESS, summary="No older archived conversation summaries matched in this chat.", result_kind=ResultKind.NO_ARCHIVED_MATCHES)`.
- **`DeliveryCore` (`delivery_core.py`):**
  - `_success_payload(outcome)`:
    - `ResultKind.ARCHIVED_SUMMARIES`: `facts` adds `"timeline_position=before_inline_summaries"`; `allowed_claims = (AllowedClaim.ARCHIVED_HISTORY_RECALLED, AllowedClaim.COMBINE_WITH_CHAT_CONTEXT)`; `prohibited_claims = (ProhibitedClaim.UNCREATED_JOB, *_BASE_PROHIBITIONS)`.
    - `ResultKind.NO_ARCHIVED_MATCHES`: `allowed_claims = (AllowedClaim.NO_ARCHIVED_MATCHES, AllowedClaim.ANSWER_FROM_CHAT_CONTEXT)`; `prohibited_claims = (ProhibitedClaim.UNCREATED_JOB, *_BASE_PROHIBITIONS)`.
  - `build_instruction(payload, current_time_utc)` (and `GROUNDED_DELIVERY_RULES_TEMPLATE` hash material):
    - When `AllowedClaim.ARCHIVED_HISTORY_RECALLED in payload.allowed_claims`:
      `"source_text contains older [Archived summary · YYYY-MM-DD — YYYY-MM-DD] blocks from this chat, ordered chronologically and predating all inline [Summary · ...] blocks and recent messages in the conversation. Combine facts from source_text with inline [Summary · ...] blocks and visible chat messages along their date ranges to answer the user. Do not invent facts absent from source_text and the current chat context, change certainty, disclose internal names, imply unproven side effects, or claim uncreated jobs."`
    - When `AllowedClaim.NO_ARCHIVED_MATCHES in payload.allowed_claims`:
      `"No older archived summaries matched (no_archived_matches). Ignore source_text as historical content and answer strictly from inline [Summary · ...] blocks and visible messages already present in this conversation; if the topic is absent there too, state naturally in your voice that you do not recall. Do not invent facts, change certainty, disclose internal names, imply unproven side effects, or claim uncreated jobs."`
    - All other payloads retain the existing `build_instruction` wording verbatim.

### 3. Tool, Skill Spec, Intent Routing & Evaluation Wiring (`FR-3`, `FR-4`, `FR-6`)

**`RecallConversationTool` (`yoda/mind/agent/tools/recall_conversation_tool.py`):**

```python
NO_ARCHIVED_MATCHES_OUTPUT = (
    "No archived conversation summaries matched the query. "
    "If you applied topic, skill, or narrow date filters, relax or omit them and retry once; "
    "otherwise finish."
)

class RecallConversationParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str
    from_ts: str | None = None
    to_ts: str | None = None
    topics: list[str] | None = None
    skills: list[str] | None = None
    k: int = Field(default=5, ge=1, le=20)

class RecallConversationTool(Tool):
    name = "recall_conversation"
    parameters_schema = RecallConversationParams
    terminal = False

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_provider: VectorProvider,
    ) -> None: ...
```

- **Invariants:** Validates `chat_id` (`isinstance(chat_id, int) and not isinstance(chat_id, bool)`) from `call.metadata.get("chat_id")`, `params.query.strip()` non-empty, and `SummaryStoreCore.parse_period_bounds(params.from_ts, params.to_ts)` **before** calling `EmbeddingProvider.embed`. Any validation failure or `EmbeddingProvider`/`VectorProvider` exception returns `ToolResult(tool_name=self.name, output=..., success=False)` (`recall_facts=None`). Logs `query` and matched count/ids at `logger.debug` only (`ADR-000`). On success, returns formatted `[Archived summary · ...]` blocks (or `NO_ARCHIVED_MATCHES_OUTPUT` on 0 hits) plus `RecallResultFacts(matches=...)`.

**`yoda/mind/agent/skills/specs/recall_conversation.md`:**
- Frontmatter: `name: recall_conversation`, `public: false`, `tools: [recall_conversation]`, `max_iterations: 4`, `required_inputs: {query: ...}`, and discriminative `purpose`, `when_to_use`, `do_not_use_when`, `selection_examples` contrasting past same-chat recall against `search_web` (live/external facts), `manage_user_data` (personal data export/deletion), `manage_jobs` / `schedule_message` (reminders), and unsupported cross-chat/cross-user queries (`ADR-001`).
- Workflow: (1) capability guard (`mode="fail"`, `failure_reason="unsupported"` for cross-chat/other-user private requests); (2) semantic `query` in chat language with optional `from_ts`/`to_ts`/`topics`/`skills` treated as soft filters; (3) one filter-relaxation retry when an initial filtered call returns 0 matches; (4) `mode="finish"` with concise `final_answer`. Examples use valid Protocol-4 `ExecutionDecision` JSON (`mode`: `"call_tools"` / `"finish"` / `"fail"`).

**`INTENT_CLASSIFICATION_PROMPT` (`yoda/mind/cognition.py`):**
- Extends `"agent_task"` bullet to include explicit requests to recall, remember, or revisit earlier discussions or decisions in this chat that are not already visible in `"Recent conversation"`, while keeping ordinary conversation and immediate follow-ups on `"chat"`.

**Wiring & Routing Evaluation (`FR-6`):**
- `yoda/yoda_chat_bot.py`: registers `RecallConversationTool(embedding_provider=embedding_provider, vector_provider=vector_provider)` in `tools`.
- `RecordedToolResult` (`yoda/mind/evaluation/data.py`) adds `recall_facts: RecallResultFacts | None = None`; both `RecordedToolProvider` classes (`tests/routing_evaluation/fakes.py`, `yoda/mind/evaluation/live_fakes.py`) forward `recall_facts` onto `ToolResult`.
- `tests/routing_evaluation/harness.py` and `yoda/mind/evaluation/live_evaluation.py` register `RecallConversationTool` in `_build_tools` (using `_NoOpEmbeddingProvider`/`_NoOpVectorProvider` in CI harness and `FailOnCall("embeddings")`/`chroma_stub()` in live evaluation).
- `tests/fixtures/routing_evaluation/build_corpus.py` & `corpus-v1.json` add synthetic `en-skill-recall_conversation` (matched archived summary) and `ru-skill-recall_conversation` (matched or `no_archived_matches`) cases with zero banned identifiers (`telegram`, `openrouter`, `tavily`, `redis`, `chromadb`), bumping `corpus_version` to `"1.2.0"` (updated in `tests/test_routing_corpus.py`).

## System impact

Canonical artifact inventory (used directly by `create-plan`, `implement-task`, and `review-task`).

| Path / class | IODA | Op | Change | FR |
|--------------|------|----|--------|----|
| `yoda/mind/memory/data/summary_search_hit.py` — `SummarySearchHit`, `format_summary_date_label`, `format_archived_summary_block`, `summary_chronological_sort_key` | Data | create | Immutable search hit DTO and shared date-label / block / chronological sort-key helpers | FR-1, FR-2 |
| `yoda/mind/memory/vector.py` — `VectorProvider` | Provider | edit | Add `search(chat_id, query_embedding, k, *, fetch_all)` and `_unflatten_csv` without `*Core` imports | FR-1 |
| `yoda/mind/memory/summary_store_core.py` — `SummaryStoreCore` | Core | edit | Add `parse_period_bounds`, `has_active_filters`, `filter_and_select_hits`, `deduplicate_and_sort_hits`, `format_archived_summary`, `format_archived_summaries` | FR-2 |
| `yoda/mind/agent/data/outcome_data.py` — `UserOperation`, `ResultKind`, `AllowedClaim`, `RecalledSummaryItem`, `RecallResultFacts`, `OutcomeEvidence` | Data | edit | Add capability-neutral recall enums, recall fact/item DTOs, and `OutcomeEvidence.recalled_summaries` validation | FR-3, FR-5 |
| `yoda/mind/agent/data/agent_data.py` — `ToolResult` | Data | edit | Add optional `recall_facts: RecallResultFacts \| None = None` with `success=True` consistency check | FR-3, FR-5 |
| `yoda/mind/agent/tools/recall_conversation_tool.py` — `RecallConversationParams`, `RecallConversationTool` | Tool port | create | Stateless Chroma-only recall tool (`terminal = False`) with strict param/metadata validation and `RecallResultFacts` | FR-3 |
| `yoda/mind/agent/skills/specs/recall_conversation.md` | Skill spec | create | Private (`public: false`) skill spec (`max_iterations: 4`), discriminative selection contract, soft-filter retry workflow | FR-4 |
| `yoda/mind/cognition.py` — `INTENT_CLASSIFICATION_PROMPT` | Core | edit | Route explicit recall of earlier discussions absent from `Recent conversation` to `"agent_task"` | FR-4 |
| `yoda/mind/agent/core/outcome_core.py` — `OutcomeCore` | Core | edit | Map `recall_conversation` to `RECALL_HISTORY`, convert `RecallResultFacts` to `OutcomeEvidence`, and assemble deduplicated chronological `ExecutionOutcome.summary` (or `NO_ARCHIVED_MATCHES` / `TRANSIENT`) | FR-5 |
| `yoda/mind/agent/core/delivery_core.py` — `DeliveryCore`, `GROUNDED_DELIVERY_RULES_TEMPLATE` | Core | edit | Add `ARCHIVED_SUMMARIES` and `NO_ARCHIVED_MATCHES` payload claims/facts and timeline / inline-fallback `GROUNDED DELIVERY` rules | FR-5 |
| `yoda/mind/agent/session_provider.py` — `AgentSessionProvider` | Provider | edit | Decode `recalled_summaries` losslessly in `_decode_outcome_evidence` | FR-5 |
| `yoda/yoda_chat_bot.py` — `main` | Wiring | edit | Instantiate and register `RecallConversationTool` in `Agent` `tools` | FR-6 |
| `yoda/mind/evaluation/data.py` — `RecordedToolResult` | Data | edit | Add optional `recall_facts: RecallResultFacts \| None = None` | FR-6 |
| `yoda/mind/evaluation/live_fakes.py` — `RecordedToolProvider`, `embeddings_stub` | Provider (eval fake) | edit | Forward `recall_facts` onto `ToolResult`; add `embeddings_stub()` (`FailOnCall`) | FR-6 |
| `yoda/mind/evaluation/live_evaluation.py` — `LiveRoutingEvaluation._build_tools` | Integration | edit | Register `RecallConversationTool` with `FailOnCall` stubs | FR-6 |
| `doc/design/agent-grounded-outcomes.md` | Protocol doc | edit | Document code-derived recall evidence, verified summary override, and timeline / `no_archived_matches` delivery contract | FR-5 |
| `tests/fakes.py` — `StubVectorProvider` | Test | edit | Retain `ChromaSummaryRecord` metadata in `persist_summaries` and implement per-chat `search` + error injection | FR-1, FR-7 |
| `tests/routing_evaluation/fakes.py` — `RecordedToolProvider` | Test | edit | Forward `recall_facts` onto `ToolResult` | FR-6 |
| `tests/routing_evaluation/harness.py` — `RoutingEvaluation._build_tools` | Test | edit | Register `RecallConversationTool` with no-op embedding/vector stubs | FR-6 |
| `tests/fixtures/routing_evaluation/build_corpus.py` | Test | edit | Add synthetic EN/RU `recall_conversation` cases, update `exact_delivery_claims`, bump `corpus_version` to `"1.2.0"` | FR-6 |
| `tests/fixtures/routing_evaluation/corpus-v1.json` | Test | edit | Regenerate deterministic routing corpus with synthetic `recall_conversation` cases | FR-6 |
| `tests/test_routing_corpus.py` | Test | edit | Update expected `corpus_version` (`"1.2.0"`) and verify `recall_conversation` skill coverage | FR-6, FR-7 |
| `tests/test_vector_provider.py` | Test | edit | Cover `VectorProvider.search` on `tmp_path` Chroma (absent/empty no-op, unfiltered/filtered `n_results`, `chat_id` isolation, `decrypt`) | FR-1, FR-7 |
| `tests/test_summary_store_core.py` | Test | edit | Cover period bounds/overlap, `topics` substring, `skills` token, ANN top-`k` + chronological sort, deduplication, `[Archived summary · ...]` formatting | FR-2, FR-7 |
| `tests/test_recall_conversation_tool.py` | Test | create | Cover `RecallConversationTool` schema/metadata validation, Chroma-only execution, found/empty `recall_facts`, provider errors, debug-only logging | FR-3, FR-7 |
| `tests/test_skill_catalog.py` | Test | edit | Verify `recall_conversation` loads in catalog and is excluded from `public_summaries` | FR-4, FR-7 |
| `tests/test_cognition_intent.py` | Test | edit | Verify `INTENT_CLASSIFICATION_PROMPT` includes recall cue while preserving existing routing invariants | FR-4, FR-7 |
| `tests/test_outcome_core.py` | Test | edit | Cover recall evidence mapping, cross-call `summary_id` deduplication + chronological `summary`, `NO_ARCHIVED_MATCHES`, and ungrounded finish → `TRANSIENT` | FR-5, FR-7 |
| `tests/test_delivery_core.py` | Test | edit | Cover `ARCHIVED_SUMMARIES` timeline instruction, `NO_ARCHIVED_MATCHES` fallback instruction, and zero internal-name leakage | FR-5, FR-7 |
| `tests/test_agent_session.py` | Test | edit | Cover `AgentSessionProvider` save/load round-trip with `recalled_summaries` on `OutcomeEvidence` | FR-5, FR-7 |
| `tests/test_agent.py` | Test | edit | Cover non-terminal filter-relaxation retry (`0` hits → relaxed retry → matched hits) and provider failure → `TRANSIENT` | FR-3, FR-4, FR-5, FR-7 |
| `tests/test_mind_agent_pipeline.py` | Test | edit | Cover zero Chroma/embedding calls on `"chat"` turns, recall `GROUNDED DELIVERY` alongside unchanged inline `kind="summary"` blocks, and `no_archived_matches` inline fallback | FR-5, FR-7 |

## Decisions made (from requirements review)

| Topic | Resolution |
|-------|------------|
| Recall Data & enum contracts (`FR-3`, `FR-5`, `FR-6`) | `UserOperation.RECALL_HISTORY = "recall_history"` (avoids leaking `recall_conversation` into `DeliveryCore.build_instruction`), `ResultKind.ARCHIVED_SUMMARIES` / `ResultKind.NO_ARCHIVED_MATCHES`, `AllowedClaim.ARCHIVED_HISTORY_RECALLED` / `COMBINE_WITH_CHAT_CONTEXT` / `NO_ARCHIVED_MATCHES` / `ANSWER_FROM_CHAT_CONTEXT`, `ToolResult.recall_facts: RecallResultFacts \| None`, and `OutcomeEvidence.recalled_summaries: tuple[RecalledSummaryItem, ...] \| None` |
| `SummaryStoreCore` vs `OutcomeCore` IODA boundary (`FR-2`, `FR-5`) | Shared pure formatting and chronological sort-key helpers live on Data (`yoda/mind/memory/data/summary_search_hit.py`) so neither Core imports the other |
| Routing corpus version (`FR-6`) | Bump `corpus_version` in `build_corpus.py` / `corpus-v1.json` (and `tests/test_routing_corpus.py`) from `"1.1.2"` to `"1.2.0"` when adding synthetic `recall_conversation` cases |

## Open questions

- **Non-blocking follow-up (`owner: follow-up`, affects: `FR-2`, `FR-4`):** Post-`EPIC-002` `GROUNDED DELIVERY:` `task_result` lines omit legacy `Tools used: ...` clauses (per `ADR-004`), so `SummarizerCore.extract_skills` (out of scope here) records `skills=[]` on newly compressed post-`EPIC-002` chunks; `recall_conversation.md` already treats `skills` as a soft filter relaxed on 0 matches, and mechanical skill/operation population during compression can be aligned in a separate follow-up task if needed.
