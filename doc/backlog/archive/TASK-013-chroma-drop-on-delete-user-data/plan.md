---
id: TASK-013
doc: plan
updated: 2026-11-28
last_step: 4.1
branch:
---

# TASK-013: chroma drop on delete user data — Implementation plan

← [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/task|Back to task]] | [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|Requirements]] | [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/design|Design]]

## Overview

`DeleteUserDataTool` clears Redis and the in-memory private DM, then leaves the TASK-008 summary collection `{collection_prefix}{user_id}` on disk. Add `VectorProvider.delete_collection` (Provider) to drop that one persistent collection by `collection_name`, call it for `user_id` only after today's Redis deletes and `MemoryProvider.forget_conversation` (Tool port), pass the existing summary-store `VectorProvider` from `yoda_chat_bot.py`, and update the `manage_user_data` delete warning so it names private-chat summary narratives and keeps group chats out of the erase. Epic delivery: `internal_compat: none` (the new constructor argument is required; no shim for a build without `VectorProvider`) and `external_contract: migrate-on-merge` (collections already stored under the configured persist directory are removed by that existing name; process start does not sweep or rewrite them). Follow-up to [[TASK-008-summary-store-and-outbox-flush/design#Decision 11: Deleted-chat Chroma lifecycle deferred to follow-up]].

## Goal / Non-goals

- **Goal:** A successful `delete_user_data` for a `user_id` leaves that private collection absent on the persistent store and leaves every other collection in place; an absent collection is a no-op; a drop error returns `success=False` with output `Failed to erase private chat summaries.`; the `manage_user_data` warning states the private-chat summary erase and does not promise group-chat erasure.
- **Non-goals:**
  - Startup sweep of Chroma collections with no Redis `chats` entry, including collections left by users deleted before this task shipped
  - Dropping group-chat collections, or any collection whose chat id is not the deleted `user_id`
  - `get_user_data` listing or exporting Chroma summaries
  - `VectorProvider.search`, `recall_conversation` (TASK-009), and real AES-GCM document encryption
  - Moving Redis or cache orchestration out of `DeleteUserDataTool` (TASK-012)
  - Compression, outbox schema, `flush_summary_outbox`, or incomplete-record reconciliation
  - Changing who may invoke `delete_user_data`

## Context to load

Read before step 1.1:

- [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/requirements|requirements]] — FR-1…FR-4 and acceptance criteria
- [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/design|design]] — Architecture, Decisions 1–6, Interfaces, System impact
- [[EPIC-001-chat-context-management/epic|EPIC-001]] — Delivery profile (`internal_compat: none`, `external_contract: migrate-on-merge`, shared branch `feat/EPIC-001-chat-context-management`). TASK-013 depends on TASK-008 and is not on the path to TASK-009.
- [[EPIC-001-chat-context-management/chat_context_management#Summary store]] — one collection per chat; `VectorProvider` owns lifecycle
- [[EPIC-001-chat-context-management/chat_context_management#Security baseline]] — drop the collection as a unit; do not read document text
- [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]] — no user-content replicas at info or above
- [[TASK-008-summary-store-and-outbox-flush/design#Decision 11: Deleted-chat Chroma lifecycle deferred to follow-up]]
- Root `AGENTS.md` (IODA) and `coding_behavior.md`
- `yoda/mind/memory/vector.py` — `collection_name`, `_collection_exists`, `list_stored_records`, `list_chat_ids`
- `yoda/mind/agent/tools/delete_user_data_tool.py` — current `execute` order
- `yoda/yoda_chat_bot.py` — `vector_provider = VectorProvider(settings=summary_store_settings)` passed into `Maintenance`, and the `DeleteUserDataTool(` call
- `yoda/mind/evaluation/live_evaluation.py` — `LiveRoutingEvaluation._build_tools`
- `tests/routing_evaluation/harness.py` — `RoutingEvaluation._build_tools`
- `tests/test_vector_provider.py`, `tests/test_agent_tools.py` (delete-user-data cases), `tests/test_skill_catalog.py`
- `yoda/mind/agent/skills/specs/manage_user_data.md`

## Pre-flight

- [ ] `task.md` `status` is `todo` or `in-progress`
- [ ] `git branch --show-current` is `feat/EPIC-001-chat-context-management`. Check out that shared epic branch if needed. Do not create `feat/TASK-013-chroma-drop-on-delete-user-data`. Leave this file's `branch:` empty.
- [ ] `git status` shows no unrelated edits in the files listed under Files & artifacts
- [ ] TASK-008 is on the branch: `VectorProvider.collection_name` and `VectorProvider._collection_exists` exist in `yoda/mind/memory/vector.py`
- [ ] `DeleteUserDataTool.__init__` still takes only `storage_api`, `scheduler_api`, and `memory_provider`. If TASK-012 has already changed that file, stop and reconcile before editing — this plan keeps Redis orchestration in the tool.
- [ ] `.venv/bin/python` exists. Invoke pytest through that binary.
- [ ] Baseline suite is green: `.venv/bin/python -m pytest`
- [ ] No LLM, Telegram, Redis, or Chroma server is required. Tests use `tmp_path` and in-memory fakes. Do not point a test at the repo `data/chroma` directory.
- [ ] Do not add an optional `vector_provider=None` or any other intermediate-build shim (`internal_compat: none`). Do not add a startup orphan sweep (`external_contract` still forbids dropping collections for users who were not deleted).

## Files & artifacts

| Path | IODA | Op | FR |
|------|------|----|----|
| `yoda/mind/memory/vector.py` — `VectorProvider.delete_collection` | Provider | edit | FR-1 |
| `yoda/mind/agent/tools/delete_user_data_tool.py` — `DeleteUserDataTool` | Tool port | edit | FR-2 |
| `yoda/yoda_chat_bot.py` — `main` | Wiring | edit | FR-3 |
| `yoda/mind/evaluation/live_evaluation.py` — `LiveRoutingEvaluation._build_tools` | Integration | edit | FR-3 |
| `tests/routing_evaluation/harness.py` — `RoutingEvaluation._build_tools` | Test | edit | FR-3 |
| `tests/test_vector_provider.py` | Test | edit | FR-1 |
| `tests/test_agent_tools.py` | Test | edit | FR-2, FR-3 |
| `yoda/mind/agent/skills/specs/manage_user_data.md` | Skill spec | edit | FR-4 |
| `tests/test_skill_catalog.py` | Test | edit | FR-4 |

No edits to `MemoryProvider`, `Maintenance`, `SummaryStoreSettings`, `settings.json`, `encrypt` / `decrypt`, or `tests/fakes.py` (`StubVectorProvider` is not a `DeleteUserDataTool` constructor).

## Stages

### Stage 1: Drop one persistent collection

**Goal:** `VectorProvider.delete_collection` removes exactly `collection_name(chat_id)` on the persistent client, returns whether a collection was removed, and leaves every other `VectorProvider` method unchanged (FR-1, [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/design#Decision 1: Drop the collection by collection_name, no-op when absent]]).

- [x] **1.1** Add `delete_collection` and lock it with persistent-client tests
  - Files: `tests/test_vector_provider.py`, `yoda/mind/memory/vector.py`
  - Action: Provider. Write the tests first (red), then implement until they pass (green). Reuse `_settings` and `_sample_record`. Add:
    - `test_vector_provider_delete_collection_drops_one_chat` — after `persist_summaries` for chats A and B, `delete_collection(A)` is `True`, `list_chat_ids()` has no A, `list_stored_records(A)` is `[]`, B's records are unchanged.
    - `test_vector_provider_delete_collection_persists_across_clients` — a second `VectorProvider` on the same `persist_directory` and prefix does not list A.
    - `test_vector_provider_delete_collection_absent_is_noop` — `delete_collection` on an id that was never persisted, and a second `delete_collection(A)`, each return `False` and do not raise; `list_stored_records(A)` stays `[]` (the collection is not recreated).
    - `test_vector_provider_delete_collection_uses_collection_prefix` — `SummaryStoreSettings.collection_prefix` other than `chat_` (for example `dm_`); the dropped name is `collection_name(chat_id)`, not a hardcoded `chat_` name.
    Implement `async def delete_collection(self, chat_id: int) -> bool` on `VectorProvider`. If `_collection_exists(chat_id)` is false, return `False` and do not call `get_or_create_collection`. If true, call `self._client.delete_collection(name=self.collection_name(chat_id))` and return `True`. Let that client error propagate. Do not call `encrypt` or `decrypt`. Leave `persist_summaries`, `list_stored_records`, `delete_summary_ids`, and `list_chat_ids` as they are. The existing tests in this file are the regression for collections that were not dropped.
  - Verify: `.venv/bin/python -m pytest tests/test_vector_provider.py`
  - Commit: `feat(TASK-013): 1.1 drop one persistent collection`

**Checkpoint Stage 1:** `.venv/bin/python -m pytest tests/test_vector_provider.py`

---

### Stage 2: Private-user delete drops that collection

**Goal:** `DeleteUserDataTool` requires the summary-store provider and drops `user_id` only after Redis and `forget_conversation`; every in-repo constructor still builds (FR-2, FR-3, Decisions 2–5). The required argument would break call sites, so wiring lands in this stage rather than after it.

- [x] **2.1** Require `vector_provider` and keep today's success text when nothing was stored
  - Files: `yoda/mind/agent/tools/delete_user_data_tool.py`, `tests/test_agent_tools.py`, `yoda/yoda_chat_bot.py`, `yoda/mind/evaluation/live_evaluation.py`, `tests/routing_evaluation/harness.py`
  - Action: Tool port, then wiring. Write the constructor updates in the existing delete tests first so they fail on the missing argument, then implement until they pass. In `tests/test_agent_tools.py` only (do not edit `tests/fakes.py`), add a local fake whose `async delete_collection(self, chat_id: int) -> bool` records chat ids and returns `False`. Pass it into `test_delete_user_data_removes_everything`, `test_delete_user_data_no_data`, `test_delete_user_data_missing_user_id`, and `test_delete_user_data_is_terminal`. Extend `test_delete_user_data_missing_user_id` so the fake is not called and `forget_calls` stays empty; output still contains `user_id` and `success` is `False`. Leave the other existing assertions: Redis `users` / `{user_id}@` profiles / matching jobs cancelled and removed / `chats` field `str(user_id)`; other users' rows and jobs remain; `forget_conversation(user_id)` on the success path; `No data found to delete.` when Redis removed nothing; `terminal_facts.result_kind` `user_data` and summary `User data deletion completed.` with no `redis` or `active_jobs` in that summary.
    `DeleteUserDataTool.__init__` gains required `vector_provider: VectorProvider` with no default. On missing `user_id`, return the current failure and do not call `forget_conversation` or `delete_collection`. On present `user_id`: today's Redis deletes, then `forget_conversation(user_id)`, then `await vector_provider.delete_collection(user_id)` — never `metadata["chat_id"]`. When the bool is `False`, do not add a summaries part, so today's `Deleted:` / `No data found to delete.` strings stay. Do not catch drop errors in this step (step 2.2). Success `logger.info` of user id and the existing counts dict runs only after `delete_collection` returns. Do not log summary document text.
    Wiring: in `yoda_chat_bot.py` `main`, pass the same `vector_provider` already built with `VectorProvider(settings=summary_store_settings)` and given to `Maintenance` into `DeleteUserDataTool`. Do not construct a second provider. In `LiveRoutingEvaluation._build_tools` and `RoutingEvaluation._build_tools`, pass a local no-op fake that implements `async delete_collection` and returns `False`. Do not use `chroma_stub()` (`FailOnCall`). Those harnesses only construct the tool and wrap it in `_RecordedTool`, whose `execute` does not call the inner tool.
  - Verify: `.venv/bin/python -m pytest tests/test_agent_tools.py -k delete_user_data tests/test_routing_evaluation.py tests/test_live_routing_evaluation.py && .venv/bin/python -c "from pathlib import Path; text = Path('yoda/yoda_chat_bot.py').read_text(); start = text.index('DeleteUserDataTool('); block = text[start:text.index(')', start)]; assert 'vector_provider=vector_provider' in block"`
  - Commit: `feat(TASK-013): 2.1 require vector provider on delete`

- [x] **2.2** Lock `user_id` targeting, chroma-only output, and drop failure
  - Files: `tests/test_agent_tools.py`, `yoda/mind/agent/tools/delete_user_data_tool.py`
  - Action: Tool port. Write these tests first (red), then implement Decisions 3 and 4 until green. Keep the step 2.1 fake returning `False` for the existing cases.
    - `test_delete_user_data_drops_user_id_not_chat_id` — `metadata["user_id"]` and a different `metadata["chat_id"]`; the recorded `delete_collection` argument is `user_id` only. `forget_conversation` still receives `user_id`.
    - `test_delete_user_data_removes_private_collection_only` — real `VectorProvider` on `tmp_path`. Persist summaries for this `user_id`, for another user, and for a group chat id that is not `user_id`. Seed Redis the way `test_delete_user_data_removes_everything` does, including another user's rows. After success: this user's collection is absent from `list_chat_ids()` and `list_stored_records(user_id)` is `[]`; the other user's collection and the group collection still hold their records; other users' Redis rows and jobs remain; `forget_conversation(user_id)` ran; output still contains the Redis parts (`user record`, profile count, scheduled jobs, `private chat metadata`) and ends with `private chat summaries`; `terminal_facts.summary == "User data deletion completed."`.
    - `test_delete_user_data_chroma_only_output` — Redis empty and `delete_collection` returns `True`: `output == "Deleted: private chat summaries."`, `success` is `True`, `terminal_facts.summary == "User data deletion completed."`, and that summary does not contain `redis` or `active_jobs`. This is the "drop runs even when Redis removed nothing" case.
    - `test_delete_user_data_drop_failure_is_not_success` — `delete_collection` raises (message includes a path-like token). `success` is `False`, `output == "Failed to erase private chat summaries."`, that token is not in `output`, `terminal_facts` is `None`, `forget_conversation(user_id)` already ran, and the success `logger.info` line `Deleted all data for user` is absent. `logger.exception` records the user id and no summary document text.
    Implement: catch any exception from `delete_collection` inside `execute`. On failure, `logger.exception` with the user id only, return `ToolResult(tool_name=self.name, output="Failed to erase private chat summaries.", success=False)` and no `terminal_facts`, and do not emit the success `logger.info`. Do not roll back Redis. On success, if the bool is `True`, append part `private chat summaries` after the existing Redis parts, then keep today's assembly (`Deleted: …` or `No data found to delete.`). The success `logger.info` may set `deleted["summaries"] = 1` only when the bool is `True`. `terminal_facts` stay `ResultKind.USER_DATA` and summary `User data deletion completed.`
  - Verify: `.venv/bin/python -m pytest tests/test_agent_tools.py -k delete_user_data`
  - Commit: `feat(TASK-013): 2.2 fail closed when the collection drop fails`

**Checkpoint Stage 2:** `.venv/bin/python -m pytest tests/test_agent_tools.py -k delete_user_data tests/test_vector_provider.py tests/test_routing_evaluation.py tests/test_live_routing_evaluation.py && .venv/bin/python -c "from pathlib import Path; text = Path('yoda/yoda_chat_bot.py').read_text(); start = text.index('DeleteUserDataTool('); block = text[start:text.index(')', start)]; assert 'vector_provider=vector_provider' in block"`

---

### Stage 3: Deletion warning matches the private-chat erase

**Goal:** Both warning surfaces name private-chat summary narratives and state that group-chat history and group-chat summary collections are not cleared. YAML frontmatter stays as it is (FR-4, [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/design#Decision 6: Warning copy only; frontmatter unchanged]]).

- [x] **3.1** Replace the workflow bullet and the example question
  - Files: `tests/test_skill_catalog.py`, `yoda/mind/agent/skills/specs/manage_user_data.md`
  - Action: Skill spec. Write `test_manage_user_data_delete_warning` first (red), then edit the spec until green. Load the production spec with `SkillCatalog.load_skill(PRODUCTION_SKILLS_DIR, "manage_user_data")` and the catalog summary with `SkillCatalog.load_catalog(PRODUCTION_SKILLS_DIR)`. Assert `summary.public is False`, `spec.name == "manage_user_data"`, and `spec.tools == ["get_user_data", "delete_user_data", "ask_user"]`. Assert `spec.instructions` contains `private-chat summary narratives stored for later recall`, `Group-chat history is not cleared`, and `group-chat summary collections are not dropped`, and does not contain `everything across all chats`. Then replace only the workflow **Delete data** bullet and the example `ask_user` question with the two strings in [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/design#Delete warning text]]. Leave the YAML frontmatter byte-for-byte, including `description`, `purpose`, `when_to_use`, `do_not_use_when`, and `selection_examples`.
  - Verify: `.venv/bin/python -m pytest tests/test_skill_catalog.py::test_manage_user_data_delete_warning tests/test_skill_catalog.py::test_production_public_summaries_excludes_manage_user_data`
  - Commit: `feat(TASK-013): 3.1 warn about private-chat summaries only`

**Checkpoint Stage 3:** `.venv/bin/python -m pytest tests/test_skill_catalog.py`

---

### Stage 4: Test sweep & coverage

**Goal:** The full suite is green and every FR acceptance criterion is already asserted by the tests named in the coverage table. No new production behavior in this stage.

- [x] **4.1** Run the full suite and check the acceptance list
  - Files: none, unless a regression in the files this plan already edits
  - Action: Run the full suite. Walk FR-1…FR-4 acceptance criteria against the tests in the coverage table. Confirm `delete_collection` is called from `DeleteUserDataTool` only, with `user_id`, and that process start does not sweep collections. Confirm `encrypt` / `decrypt`, `MemoryProvider`, `Maintenance`, `SummaryStoreSettings`, and `settings.json` are untouched. If the suite fails because of this task, fix that regression here. Do not add an orphan sweep, a group-chat drop, or a Telegram manual session — acceptance is these tests plus the skill-text assertions from step 3.1.
  - Verify: `.venv/bin/python -m pytest`
  - Commit: `test(TASK-013): 4.1 full suite`

**Checkpoint Stage 4:** `.venv/bin/python -m pytest`

## Stage dependencies

```mermaid
graph LR
    S1[Stage 1 Provider drop] --> S2[Stage 2 Tool and wiring]
    S2 --> S3[Stage 3 Skill warning]
    S3 --> S4[Stage 4 Test sweep]
```

Execute in this order. Stage 3 does not read Stage 2's code; it stays after Stage 2 so each checkpoint is one slice.

## FR coverage (traceability)

| FR | Steps | Verification |
|----|-------|--------------|
| FR-1 | 1.1, 4.1 | `tests/test_vector_provider.py::test_vector_provider_delete_collection_drops_one_chat`, `test_vector_provider_delete_collection_persists_across_clients`, `test_vector_provider_delete_collection_absent_is_noop`, `test_vector_provider_delete_collection_uses_collection_prefix`; existing tests in that file cover undropped collections |
| FR-2 | 2.1, 2.2, 4.1 | `tests/test_agent_tools.py` `test_delete_user_data_removes_everything`, `test_delete_user_data_no_data`, `test_delete_user_data_missing_user_id`, `test_delete_user_data_drops_user_id_not_chat_id`, `test_delete_user_data_removes_private_collection_only`, `test_delete_user_data_chroma_only_output`, `test_delete_user_data_drop_failure_is_not_success` |
| FR-3 | 2.1, 4.1 | `yoda/yoda_chat_bot.py` passes the existing `vector_provider`; `tests/test_routing_evaluation.py` and `tests/test_live_routing_evaluation.py` construct the tool; `tests/test_agent_tools.py` passes a fake or a real `VectorProvider` |
| FR-4 | 3.1, 4.1 | `tests/test_skill_catalog.py::test_manage_user_data_delete_warning` |

## Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| `ClientAPI.delete_collection` raises `ValueError` when the name is missing | High if called blindly | Absent-collection deletes fail the tool and can create a false "erase failed" result | Step 1.1: `_collection_exists` first, return `False`, and do not call the client. Locked by `test_vector_provider_delete_collection_absent_is_noop`. |
| A second `PersistentClient` on the same directory still lists the dropped collection | Low | FR-1 persistence fails; private summaries remain readable after a new process starts | Step 1.1 opens a second `VectorProvider` on the same directory. If that fails, fix the client delete. Do not switch to discarding the in-process handle only. |
| Drop fails after Redis and `forget_conversation` already ran | Low in tests; medium if the persist directory is locked in production | User is already cleared in Redis and memory while `execute` returns `success=False` | Decision 2 and Decision 3. Step 2.2 does not roll back Redis. A retry still calls `delete_collection` when Redis removed nothing (`test_delete_user_data_chroma_only_output`, `test_delete_user_data_drop_failure_is_not_success`). |
| A `DeleteUserDataTool(` call site is missed | Medium | `TypeError` at import or at the next tool build | Step 2.1 updates the four sites found in the tree: `yoda_chat_bot.py`, `live_evaluation.py`, `harness.py`, `test_agent_tools.py`. Stage 2 checkpoint runs the routing and live-eval suites plus the `yoda_chat_bot.py` call-block assert. |
| Only the workflow bullet is edited, leaving the example "everything across all chats" | High if Decision 6 is applied halfway | FR-4 still promises group-chat erasure | Step 3.1 replaces both surfaces and asserts the old phrase is absent from `spec.instructions`. |
| Success or failure logs include summary document text | Low | ADR-000 violation | `logger.exception` gets the user id only. The info log stays user id plus delete counts. Step 2.2 asserts the failure output is the fixed string and does not contain the exception text. |

## Rollback

- Code: `git revert` the TASK-013 commits on `feat/EPIC-001-chat-context-management`. No Redis key rename and no collection rename, so the previous tool and provider come back with the revert. Process start must still not sweep collections.
- Chroma: no plan step writes the developer or production persist directory (tests use `tmp_path` only). After this code is running, a live `delete_user_data` that returns success has already deleted that `user_id` collection. Reverting the code does not recreate it. Restore that chat only from an external backup of the configured persist directory. Do not add a startup sweep on the way back.
- Redis: no new keys. A live delete still removes the same Redis fields as today, and a failed drop does not restore them (Decision 2). There is no new Redis rollback.

## Definition of Done

- [x] All plan steps checked
- [x] FR-1…FR-4 acceptance criteria pass
- [x] Full suite green: `.venv/bin/python -m pytest`
- [x] IODA + coding guidelines (root `AGENTS.md`, `coding_behavior.md`) respected: Chroma stays inside `VectorProvider`; the tool calls the injected provider; no new Integration, Core, Data, or API type
- [x] `manage_user_data.md` workflow bullet and example question match [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/design#Delete warning text]]; YAML frontmatter unchanged
- [x] No startup orphan sweep, no group-collection drop, `encrypt` / `decrypt` unchanged
- [x] No new ADR (collection lifecycle stays on `VectorProvider`, per design)
- [x] `task.md`: `status: done`, `updated:` the close-out date
- [x] `design.md` updated if execution diverged from Decisions 1–6
