---
id: TASK-013
doc: requirements
updated: 2026-11-27
---

# TASK-013: chroma drop on delete user data — Requirements

← [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/task|Back to task]]

## Context

`DeleteUserDataTool` is the `manage_user_data` deletion path. When `user_id` is present it removes that user's Redis user, profile, job, and private-chat fields, calls `MemoryProvider.forget_conversation(user_id)`, and returns success. It never touches Chroma.

After TASK-008, flushed summary narratives for a private DM live in a persistent per-chat collection named `{collection_prefix}{chat_id}` (default `chat_{user_id}`). Those records survive `delete_user_data`, so a user who was told they would be forgotten still has recallable private-chat summaries on disk. Group-chat collections are a different chat id and are outside this tool today.

This task closes that leak for the private chat only. Epic delivery profile: `internal_compat: none` (no mid-epic deploy), `external_contract: migrate-on-merge` (collections already written under `data/chroma` must be droppable after merge). Stakeholders: the user who confirms deletion, and operators who rely on the forgotten promise in [[ADR-000-sensitive-data-persistence]] and [[chat_context_management#Security baseline]].

## Functional requirements

### FR-1: Drop one per-chat collection

`VectorProvider` must expose `delete_collection(chat_id)` that removes the collection for that chat and no other.

**Acceptance criteria:**
- [ ] The collection removed is the one `collection_name(chat_id)` already names (`{collection_prefix}{chat_id}`; default prefix `chat_`, so `chat_{chat_id}`).
- [ ] After summaries have been persisted for chat A, `delete_collection(A)` leaves A absent from `list_chat_ids()`. A later `list_stored_records(A)` is empty and does not recreate the collection.
- [ ] Calling `delete_collection` when that collection is already absent does not raise and does not create an empty collection.
- [ ] `delete_collection(A)` does not remove or change records in chat B's collection.
- [ ] A new `VectorProvider` opened on the same persist directory after the drop does not list chat A (the drop hits the persistent store, not a process-local handle only).
- [ ] `persist_summaries`, `list_stored_records`, `delete_summary_ids`, and `list_chat_ids` keep their current behavior for collections that were not dropped.

### FR-2: Private-user delete drops that user's collection

`DeleteUserDataTool` must take a `VectorProvider` and, on the existing success path (`user_id` present), drop the private collection for `user_id`.

**Acceptance criteria:**
- [ ] Missing `user_id` still returns `success=False` with `user_id` in the output, does not call `forget_conversation`, and does not drop any collection.
- [ ] When `user_id` is present, the tool drops the collection for `user_id`, including when `metadata["chat_id"]` is a different id. It does not drop the collection for that other `chat_id`.
- [ ] The drop runs even when Redis removed nothing (no user, profile, job, or `chats` field for that user).
- [ ] After a successful result, that user's collection is absent. A collection for another user, and a collection whose chat id is not this `user_id` (group chat), are still present.
- [ ] `forget_conversation(user_id)` still runs on this success path.
- [ ] Redis behavior is unchanged: the user's `users` field, `user_profiles` fields prefixed with `{user_id}@`, matching scheduled jobs (cancelled and removed), and the `chats` field `str(user_id)` are removed; other users' rows and jobs remain.
- [ ] With no private collection, the existing result text still holds: a full Redis delete reports the user record, profile count, scheduled jobs, and private chat metadata; a delete with no Redis rows reports that no data was found. Successful results still carry `terminal_facts` with `result_kind` `user_data` and summary `User data deletion completed.`, and that summary does not contain storage key names (`redis`, `active_jobs`).
- [ ] If the collection drop fails, `execute` does not return `success=True`.

### FR-3: Production wiring uses the summary-store provider

The running bot must pass the summary-store `VectorProvider` into the tool. Other in-repo constructions must still build.

**Acceptance criteria:**
- [ ] `yoda_chat_bot.py` constructs `DeleteUserDataTool` with the same `VectorProvider` instance it builds for the summary store.
- [ ] `yoda/mind/evaluation/live_evaluation.py`, `tests/routing_evaluation/harness.py`, and `tests/test_agent_tools.py` still construct `DeleteUserDataTool` by passing a provider (a real provider or a fake with `delete_collection`).

### FR-4: Deletion warning matches the private-chat erase

`manage_user_data` skill copy must describe the private-chat summary erase and must not promise group-chat erasure.

**Acceptance criteria:**
- [ ] The delete warning in `yoda/mind/agent/skills/specs/manage_user_data.md` states that private-chat summary narratives stored for later recall are permanently erased.
- [ ] That warning still states that group-chat history is not cleared, and it does not promise that group-chat summary collections are dropped.
- [ ] Skill name, `public: false`, and the tool list (`get_user_data`, `delete_user_data`, `ask_user`) stay as they are.

## Constraints & assumptions

- **internal_compat: none.** Member tasks share one branch and are not deployed between each other. No requirement that `delete_user_data` keep working against a build that has no `VectorProvider`.
- **external_contract: migrate-on-merge.** Collections already stored by TASK-008 under the configured persist directory must be removable by FR-1 with no record rewrite. Process start must not drop collections for users who were not deleted. A boot-time sweep of orphan collections is out of scope in the task, not waived by `internal_compat`.
- **IODA.** `VectorProvider` remains the only Chroma adapter. The tool may call it. This task does not add an Integration or move Redis orchestration into `MemoryProvider` (that is TASK-012). `forget_conversation` stays the in-memory drop.
- **Identity of the private chat.** Telegram private chat id equals `user_id`. The tool already keys Redis `chats` and `forget_conversation` by `user_id`. The collection drop uses that same id.
- **Fail the forgotten promise closed.** A success result means the private collection is gone. A drop error is not swallowed into `success=True`. Whether that surfaces as a raised exception or `success=False` is a design choice.
- **Chroma-only output text.** When Redis has no rows but a private collection existed, success and collection absence are required. Whether `output` stays `No data found to delete.` or mentions the summaries is a design choice.
- **Order.** Relative order of the Redis deletes, `forget_conversation`, and `delete_collection` is a design choice, as long as a successful return satisfies FR-2.
- **Unflushed outbox.** Entries still only on the in-memory `Conversation` disappear because `forget_conversation` already drops that object. This task does not change Maintenance flush, add a flush/delete lock, or define interleaving when a flush already holds the conversation.
- **Logging.** Do not log summary document text. ADR-000: no user-content replicas at info or above. The existing info log of user id and Redis delete counts may stay.
- **Encryption.** Drop the collection as a unit. Do not decrypt documents and do not change the identity `encrypt` / `decrypt` hooks.

## Out of scope

- Startup sweep of Chroma collections that have no Redis `chats` entry, including collections left by users deleted before this task shipped
- Dropping group-chat collections, or any collection whose chat id is not the deleted `user_id`
- `get_user_data` listing or exporting Chroma summaries
- `VectorProvider.search`, `recall_conversation` (TASK-009), and real AES-GCM document encryption
- Moving Redis or cache orchestration out of `DeleteUserDataTool` (TASK-012)
- Compression, outbox schema, `flush_summary_outbox`, or incomplete-record reconciliation
- Changing who may invoke `delete_user_data` (still `manage_user_data` after user confirmation)
