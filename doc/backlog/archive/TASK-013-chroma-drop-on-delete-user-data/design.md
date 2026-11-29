---
id: TASK-013
doc: design
updated: 2026-11-28
---

# TASK-013: chroma drop on delete user data — Design

← [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/task|Back to task]] | [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|Requirements]]

## Solution overview

`VectorProvider` gains `delete_collection(chat_id)`, which drops the one persistent collection `collection_name(chat_id)` already names and leaves every other collection untouched. `DeleteUserDataTool` takes that provider and, on the existing `user_id` success path, keeps today's Redis deletes and `MemoryProvider.forget_conversation(user_id)`, then drops the private collection for `user_id` (Telegram private chat id equals `user_id`; `metadata["chat_id"]` is ignored). The tool returns success only after that drop returns. Wiring passes the same summary-store `VectorProvider` instance `yoda_chat_bot.py` already builds. The `manage_user_data` delete warning names private-chat summary narratives and keeps group chats out of the erase. This applies [[chat_context_management#Summary store]] (one collection per chat, `VectorProvider` owns lifecycle) and [[chat_context_management#Security baseline]] / [[ADR-000-sensitive-data-persistence]] (drop the collection as a unit; do not read or log document text). `internal_compat: none` — the new constructor argument is required. `external_contract: migrate-on-merge` — collections already stored under `data/chroma` are removed by that existing name; process start does not sweep or rewrite them.

## Architecture

```mermaid
flowchart TD
    subgraph wiring ["Wiring"]
        W["yoda_chat_bot.py"]
    end
    subgraph toolport ["Tool port"]
        T["DeleteUserDataTool"]
    end
    subgraph provider ["Provider"]
        VP["VectorProvider"]
        MP["MemoryProvider"]
    end
    subgraph api ["API"]
        ST["StorageApi"]
        SC["SchedulerApi"]
    end
    subgraph external ["External"]
        CH["Chroma persist directory"]
        RD["Redis"]
    end

    W -->|same summary-store instance| VP
    W -->|inject| T
    T -->|hdel users, profiles, jobs, chats| ST
    T -->|cancel matching jobs| SC
    T -->|forget_conversation user_id| MP
    T -->|delete_collection user_id| VP
    ST --> RD
    VP --> CH
```

| Component | IODA | Role |
|-----------|------|------|
| `VectorProvider` | Provider | Only Chroma adapter. New method drops one per-chat collection on the persistent client. `encrypt` / `decrypt` stay identity hooks and are not called on this path. |
| `DeleteUserDataTool` | Tool port | Already injects `StorageApi`, `SchedulerApi`, and `MemoryProvider`. Adds `VectorProvider` the same way. Calls the provider; does not become an Integration and does not absorb Redis orchestration (`TASK-012` stays out of scope). |
| `yoda_chat_bot.py` | Wiring | Passes the existing `vector_provider` into `DeleteUserDataTool`. No new store, no startup sweep. |
| `manage_user_data` spec | Skill spec | Delete-warning prose and the example `ask_user` question. YAML frontmatter stays as it is. |

No new Integration, Core, Data, or API type. Chroma stays inside `VectorProvider`, matching TASK-008. A tool calling an injected Provider is the existing tool-port pattern (`UpdateProfileTool` → `MemoryProvider`).

## Key decisions

### Decision 1: Drop the collection by `collection_name`, no-op when absent

**Context:** [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|FR-1]] and `external_contract: migrate-on-merge`. Chroma's `ClientAPI.delete_collection(name)` raises `ValueError` when the name is missing. `list_stored_records` already returns `[]` without creating a collection when `_collection_exists` is false. Startup orphan sweep, group-chat drops, and document decryption are out of scope.
**Options:** (A) `client.delete_collection` and catch every error as a no-op; (B) `_collection_exists`, then `delete_collection(name=collection_name(chat_id))`, return whether a collection was removed; (C) delete ids inside the collection and leave the empty collection.
**Choice:** B. Absent → return `False` and do not call the client (so the absent path does not raise and does not `get_or_create`). Present → `delete_collection` on the same `PersistentClient`, then return `True`. Any error from that call propagates. Other methods stay as they are, so a later `list_stored_records` on a dropped chat stays empty and does not recreate the collection. A second `VectorProvider` on the same `persist_directory` sees the drop because it is a client delete, not a handle discard. Not an ADR candidate: collection lifecycle already belongs to `VectorProvider` in the master design.
**FR:** FR-1

### Decision 2: Redis and forget stay first; success waits on the drop

**Context:** [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|FR-2]]. Order of Redis deletes, `forget_conversation`, and `delete_collection` is a design choice. A successful return must have dropped `user_id` and must still have run `forget_conversation(user_id)`. Unflushed outbox entries disappear with `forget_conversation`. Interleaving with a flush that already holds the `Conversation` is out of scope (no new lock).
**Options:** (A) drop Chroma, then today's Redis deletes and `forget_conversation`; (B) keep today's Redis deletes and `forget_conversation`, then `delete_collection(user_id)`, then build the result; (C) add a flush/delete lock and a rollback of Redis on drop failure.
**Choice:** B. The working Redis and in-memory path stays in its current order. `execute` reaches `ToolResult(success=True)` only after `delete_collection` returns. A failed drop leaves Redis and the in-memory private DM already cleared; the result is not success, and a retry still drops the collection because the drop runs even when Redis removed nothing. C is out of scope. A is a larger reorder and still cannot define the flush race this task leaves undefined.
**FR:** FR-2

### Decision 3: Drop failure returns `success=False`

**Context:** [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|FR-2]] — a drop error must not come back as `success=True`. `ToolResult` rejects `terminal_facts` when `success` is false. `Agent._execute_single_tool` also turns a raised exception into `success=False`, but the FR is on `execute` itself.
**Options:** (A) let the exception propagate; (B) catch it inside `execute` and return `success=False` with no `terminal_facts`.
**Choice:** B. `output` is the fixed string `Failed to erase private chat summaries.` The exception text stays out of `output` (it can carry a collection name or path). `logger.exception` records the failure with the user id and no summary document text. The success-path `logger.info` of user id and delete counts runs only after the drop returns. Redis is not rolled back.
**FR:** FR-2

### Decision 4: Mention summaries in `output` only when a collection was removed

**Context:** [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|FR-2]] and the chroma-only output choice. With no private collection, a Redis-empty delete must still report `No data found to delete.` `terminal_facts.summary` stays `User data deletion completed.` and must not contain `redis` or `active_jobs`.
**Options:** (A) always keep today's `output`, including `No data found to delete.` when only Chroma had rows; (B) `delete_collection` returns `bool`, and the tool appends `private chat summaries` to the existing `Deleted:` parts only when that return is `True`.
**Choice:** B. Redis-empty and no collection: `No data found to delete.` Redis-empty and a collection was removed: `Deleted: private chat summaries.` Redis parts present: same part list as today, and `, private chat summaries` added at the end only when the return is `True`, so existing substring checks still match. `terminal_facts` on every successful result stay `result_kind` `user_data` and summary `User data deletion completed.`
**FR:** FR-2

### Decision 5: Required provider, same summary-store instance

**Context:** [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|FR-3]]. `internal_compat: none`, so a build without `VectorProvider` is not a supported intermediate. `yoda_chat_bot.py` already constructs one `VectorProvider(settings=summary_store_settings)` and passes it to `Maintenance`.
**Options:** (A) optional `vector_provider=None` that skips the drop; (B) required `vector_provider` argument, production uses that existing instance; harnesses pass a local fake that implements `delete_collection`.
**Choice:** B. No default. `LiveRoutingEvaluation._build_tools` and `RoutingEvaluation._build_tools` pass a no-op fake because those harnesses only construct the tool and then wrap it in `_RecordedTool` (the wrapper's `execute` does not call the inner tool). `tests/test_agent_tools.py` passes a recording fake or a real `VectorProvider` on `tmp_path`.
**FR:** FR-3

### Decision 6: Warning copy only; frontmatter unchanged

**Context:** [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|FR-4]]. The delete warning is the workflow bullet and the example `ask_user` question. The example currently says "everything across all chats", which promises group-chat erasure. YAML `name`, `public: false`, and the `tools` list must stay. `description` / `purpose` / selection fields are not part of this change.
**Options:** (A) edit the workflow bullet only; (B) edit the workflow bullet and the example question; leave the YAML frontmatter byte-for-byte.
**Choice:** B. Both warning surfaces state that private-chat summary narratives stored for later recall are permanently erased, state that group-chat history is not cleared, and state that group-chat summary collections are not dropped.
**FR:** FR-4

## Interfaces

### `VectorProvider.delete_collection`

```python
async def delete_collection(self, chat_id: int) -> bool:
    """Drop collection_name(chat_id) on the persistent client.

    Returns True when a collection was removed, False when it was already
    absent. Does not create a collection. Does not call encrypt or decrypt.
    Raises if the client delete fails after the collection was present.
    """
```

Absent check is the existing `_collection_exists`. The client call is `self._client.delete_collection(name=self.collection_name(chat_id))`. `persist_summaries`, `list_stored_records`, `delete_summary_ids`, `list_chat_ids`, `encrypt`, and `decrypt` are unchanged.

### `DeleteUserDataTool`

```python
def __init__(
    self,
    storage_api: StorageApi,
    scheduler_api: SchedulerApi,
    memory_provider: MemoryProvider,
    vector_provider: VectorProvider,
) -> None: ...
```

`execute` when `user_id` is missing: same `success=False` result as today (`output` contains `user_id`). Do not call `forget_conversation` or `delete_collection`.

`execute` when `user_id` is present:

1. Today's Redis deletes (users, `{user_id}@` profiles, matching jobs cancelled and removed, `chats` field `str(user_id)`).
2. `forget_conversation(user_id)`.
3. `await vector_provider.delete_collection(user_id)` — never `metadata["chat_id"]`.
4. On exception from step 3: `logger.exception` with the user id, no document text; return `ToolResult(tool_name=self.name, output="Failed to erase private chat summaries.", success=False)` and no `terminal_facts`. Do not emit the success `logger.info`.
5. On return: if the bool is `True`, add part `private chat summaries`. Then the same part assembly as today (`Deleted: …` or `No data found to delete.`). Success `logger.info` may include a summaries count in the existing counts dict. Return `success=True` with `terminal_facts=TerminalResultFacts(result_kind=ResultKind.USER_DATA, summary="User data deletion completed.")`.

### Delete warning text

Workflow bullet in `yoda/mind/agent/skills/specs/manage_user_data.md` (YAML frontmatter unchanged):

```markdown
   - **Delete data**: first call `ask_user` to warn that **all** their private data will be permanently erased — profile, preferences, scheduled reminders, private chat metadata in Redis, the in-memory private DM transcript, and private-chat summary narratives stored for later recall. Group-chat history is not cleared, and group-chat summary collections are not dropped. They will be completely "forgotten". After the user confirms, call `delete_user_data`. If the user declines, set final_answer acknowledging their decision.
```

Example question:

```text
This will permanently erase your profile, preferences, scheduled reminders, private chat, and private-chat summary narratives stored for later recall. Group-chat history is not cleared, and group-chat summary collections are not dropped. Are you sure?
```

### Tests that lock the contract

`tests/test_vector_provider.py` (real persistent client on `tmp_path`):

- After `persist_summaries` for A and B, `delete_collection(A)` returns `True`, `list_chat_ids()` has no A, `list_stored_records(A)` is `[]`, B's records are unchanged.
- A second `VectorProvider` on the same directory does not list A.
- A second `delete_collection(A)` returns `False` and does not raise.
- `list_stored_records(A)` after that is still `[]` (collection was not recreated).
- One case uses a `collection_prefix` other than `chat_` so the dropped collection is `collection_name(chat_id)`.

`tests/test_agent_tools.py`:

- Existing delete cases construct the tool with a provider whose `delete_collection` returns `False`. Output strings, Redis assertions, `forget_conversation`, missing `user_id`, and `terminal_facts` stay as they are today. Missing `user_id` does not call `delete_collection`.
- `metadata["chat_id"]` different from `user_id`: the recorded chat id is `user_id` only.
- Real `VectorProvider`: after success, that user's collection is absent; another user's collection and a group chat id's collection remain; Redis behavior for other users stays.
- Redis-empty and `delete_collection` returns `True`: `output == "Deleted: private chat summaries."`, `success` is `True`, `terminal_facts.summary == "User data deletion completed."`.
- `delete_collection` raises: `success` is `False`, `output == "Failed to erase private chat summaries."`, `terminal_facts` is `None`.

`tests/test_skill_catalog.py`: load production `manage_user_data`; assert the warning phrases above; assert `name`, `public is False`, and tools `get_user_data`, `delete_user_data`, `ask_user`.

## System impact

| Path / class | IODA | Change | FR |
|--------------|------|--------|----|
| `yoda/mind/memory/vector.py` — `VectorProvider.delete_collection` | Provider | **edit** — drop one persistent collection by `collection_name`; return `bool`; no-op when absent | FR-1 |
| `yoda/mind/agent/tools/delete_user_data_tool.py` — `DeleteUserDataTool` | Tool port | **edit** — require `vector_provider`; after Redis + `forget_conversation`, drop `user_id`; success text and failure result per Decisions 2–4 | FR-2 |
| `yoda/yoda_chat_bot.py` — `main` | Wiring | **edit** — pass the existing summary-store `vector_provider` into `DeleteUserDataTool` | FR-3 |
| `yoda/mind/evaluation/live_evaluation.py` — `LiveRoutingEvaluation._build_tools` | Integration | **edit** — construct `DeleteUserDataTool` with a local fake that implements `delete_collection` | FR-3 |
| `tests/routing_evaluation/harness.py` — `RoutingEvaluation._build_tools` | Test | **edit** — same constructor fake | FR-3 |
| `tests/test_vector_provider.py` | Test | **edit** — drop, isolation, absent no-op, no recreate, second client, non-default prefix | FR-1 |
| `tests/test_agent_tools.py` | Test | **edit** — provider arg on existing cases; `user_id` vs `chat_id`; real collection gone; group collection kept; chroma-only output; drop failure | FR-2, FR-3 |
| `yoda/mind/agent/skills/specs/manage_user_data.md` | Skill spec | **edit** — workflow bullet and example question only; YAML frontmatter unchanged | FR-4 |
| `tests/test_skill_catalog.py` | Test | **edit** — assert warning phrases and unchanged `name` / `public` / tools | FR-4 |

No edits to `MemoryProvider`, `Maintenance`, `SummaryStoreSettings`, `settings.json`, `encrypt` / `decrypt`, or `StubVectorProvider` (`tests/fakes.py` is not a `DeleteUserDataTool` constructor).

## Decisions made (from requirements review)

| Topic | Resolution |
|-------|------------|
| Requirements review | Pass on completeness, feasibility, testability, consistency, project-design alignment, IODA, traceability, and unambiguity. No FR patch. |
| Drop failure shape | Decision 3 — `execute` returns `success=False` |
| Chroma-only `output` | Decision 4 — `Deleted: private chat summaries.` only when a collection was removed |
| Call order | Decision 2 — Redis, `forget_conversation`, `delete_collection`, then success |
| TASK-012 | Still `todo` and out of scope. This task keeps `forget_conversation(user_id)` and leaves Redis orchestration in the tool. |
| ADR | None. Collection drop is the TASK-008 Decision 11 follow-up, inside the existing `VectorProvider` lifecycle. |

## As-built notes (close-out reconciliation)

No `implementation-notes.md`. Review verdict `pass`. Execution matches Decisions 1–6, the interfaces, and the system impact table. No design divergence.

## Open questions

None.
