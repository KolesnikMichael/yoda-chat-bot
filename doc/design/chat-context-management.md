---
title: "chat context management"
updated: 2026-11-30
tags:
  - memory
  - compression
  - recall
---

# Chat context management

Durable protocol for bounding a long-running chat: compress older dialogue
into parallel inline summaries, refresh participant snapshots, externalise
evicted summaries into a per-chat vector store, and recall them only when
asked. External behavior lives in
[[specs/conversation-memory|conversation memory]]. Recall claim rules live in
[[design/agent-grounded-outcomes|grounded outcomes]]. The summarizer prompt
lives in [[design/prompts/summarizer|summarizer prompt]].

Historical source: EPIC-001 master design. Migrations, task tables, and
local signatures stay in that epic folder.

Related: [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]],
[[design/decisions/ADR-001-users-isolation|ADR-001]],
[[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]].

## Architecture

```mermaid
flowchart LR
    Ingest["Ingest"] --> Memory["Conversation state"]
    Loop["Maintenance loop"] --> Compress["Compression"]
    Loop --> Flush["Outbox flush"]
    Compress --> Memory
    Compress --> Summarizer["Summarizer"]
    Flush --> Embed["Embeddings"]
    Flush --> Store["Per-chat vector store"]
    Chat["Ordinary chat reply"] --> Memory
    Recall["Recall skill"] --> Embed
    Recall --> Store
```

- Ordinary chat replies read inline summaries and the live tail. They do
  not embed a query or search the vector store.
- Compression and flush share one maintenance loop and never call each
  other. A failed flush does not roll back a committed compression.
- Recall searches only the current chat's collection. It does not read
  inline messages or the pending-vectorization outbox, and it does not
  insert retrieved summaries back into the inline summary list.

## Message model

Every message has a producer-assigned `kind`: `prompt`, `user`,
`assistant`, `task_result`, `user_introduction`, or `summary`.

**Visible** kinds are `user` and `assistant`, including a spoken reminder
or scheduled delivery stored as `assistant`. They alone increment
`visible_messages` and advance `last_visible_at`. `prompt`, `summary`,
`task_result`, and `user_introduction` are non-visible: they do not count
toward thresholds, do not advance `last_visible_at`, and do not split a
quiet gap.

Any compression boundary is then shifted forward so the kept live tail
starts at a `user` message, in private and group chats alike. Alignment
does not require a `user_introduction` in the forward slice. Introductions
that fall into the compressed chunk are stripped before summarization and
refreshed on apply.

## Conversation counters

These five fields travel with the conversation stash:

- `last_visible_at` — timestamp of the latest visible message (`0.0` if
  none).
- `last_compressed_at` — snapshot time of the last **successful**
  compression. Failed or aborted runs leave it unchanged.
- `visible_messages` — count of `user` and `assistant` messages. A
  successful apply decrements it by the visible count of the compressed
  chunk.
- `introduced_users` — participants who currently have a
  `user_introduction` in the live tail.
- `pending_vectorization` — summaries evicted from the inline list and not
  yet flushed. Updated in the same in-memory conversation as the apply, so
  a graceful-shutdown stash captures both.

A conversation with any visible message and `last_compressed_at == 0.0`
counts as changed since the last compression.

`Chat.history` is an audit log, not a copy of the dialogue. Each
successful compression appends one `compression` event: snapshot time,
the new summary id, visible count, content time range, and an `evicted`
list (possibly empty) of `{summary_id, added_at}`. At the cap the list
has one entry; when the inline count was already over the cap it has two.

## Compression triggers

Two algorithms. If both qualify on the same tick, the size trigger wins.

Settings live under `mind.memory.chat_compression`. The maintenance tick
is `mind.maintenance.tick_minutes` (default 60).

| Setting | Default | Role |
|---------|---------|------|
| `size_trigger_threshold` | 300 | Visible-count emergency cutoff |
| `min_chunk_length` | 30 | Minimum kept visible tail and minimum chunk worth summarizing |
| `max_summary_count` | 30 | Inline summary cap |
| `gap_to_trigger_ratio` | 0.5 | Gap threshold = quiet runs × ratio |
| `quiet_runs_before_compression.private` | 8 | Quiet ticks before timeout compression |
| `quiet_runs_before_compression.group` | 8 | Same, per chat type |
| `outbox_health_threshold` | 10 | Warn when one chat's outbox exceeds this |

### Size trigger

Fires when `visible_messages > size_trigger_threshold`. Halve by visible
count (older half compressed, newer half kept), then apply boundary
alignment. This is the safety net, not the primary path.

### Timeout trigger

Primary path. Fires only when all of the following hold:

1. `visible_messages > 2 * min_chunk_length`.
2. `last_visible_at > last_compressed_at`.
3. No visible message for at least N maintenance ticks, where N is the
   private or group `quiet_runs_before_compression`.

Window selection walks backward over visible messages only:

1. Skip at least `min_chunk_length` visible messages (the kept tail).
2. Keep walking until the gap between two consecutive visible messages is
   strictly greater than `N * gap_to_trigger_ratio` ticks.
3. Place the boundary in that gap. Non-visible messages inside the gap
   stay with the next burst (the live tail).
4. If no such gap exists, abort as a no-op. Do not fall back to halving.
5. Skip a leading `prompt` and existing `summary` blocks. Compress
   everything before the boundary into **one** new summary.

The kept tail therefore holds at least `min_chunk_length` visible
messages and starts at a `user` message. A chat with no internal pause
longer than the gap threshold is left for the size trigger.

### Parallel summaries

Existing inline summaries are never re-summarized. A later run appends a
new summary after the previous ones. Downstream readers treat summaries
as a chronological list, not a single rolling summary.

When a successful run at `max_summary_count` inserts one summary, it
evicts the oldest inline summary into `pending_vectorization`. When the
inline count is already above the cap, that run evicts the two oldest,
so excess shrinks by one per successful compression. One apply never
evicts more than two. Aborted runs evict nothing. Eviction bounds the
inline list; the vector store keeps the evicted narratives.

## Participant introductions

A `user_introduction` is a non-visible snapshot of the `(user, chat)`
profile, inserted immediately before that participant's first `user`
message in the live tail.

On ingest of a `user` message: if `user_id` is already in
`introduced_users`, do nothing. Otherwise insert one snapshot from the
current profile and add the id. There is no extra trigger for silence or
for a profile change between compressions.

During compression:

- Strip every `user_introduction` in the chunk before the summarizer
  call. Those markers are not content. Remember the removed user ids.
- After profile deltas commit and after FIFO eviction, scan the tail
  after the new summary. If that user still has a `user` message there,
  insert a fresh snapshot from the updated profile. If not, drop them
  from `introduced_users`; the next message reintroduces them.

The same rule covers private and group chats. Messages that arrive while
summarization is in flight are reconciled at commit, not inside the
snapshot copy. After commit, every `user` author in the live tail has an
introduction before their first tail message and is in
`introduced_users`.

## Compression apply

Snapshot and commit each hold the conversation lock briefly. The
summarizer call runs on a private copy and does not block ingest.
`messages` is append-only during the call, so arrivals are exactly the
suffix past the snapshotted length.

On the copy, in order:

1. Select the window.
2. Strip introductions from the chunk.
3. One summarizer call (narrative, topics, profile deltas). Invalid
   output or a failed call aborts the run and leaves the live
   conversation unchanged.
4. Participants and skills are filled from the chunk, not from the model.
5. Commit profile deltas **before** refreshing introductions.
6. Replace the chunk with one new `summary` block.
7. FIFO-evict into `pending_vectorization` as in
   [Parallel summaries](#parallel-summaries).
8. Refresh introductions on the copy's tail, using the summary's index
   after eviction.
9. Decrement `visible_messages` by the chunk's visible count and set
   `last_compressed_at` to the snapshot time.
10. Append the `compression` audit event, including the evicted ids.

Commit replaces the snapshotted prefix with the copy and grafts arrivals
after it. Visible counts add the arrivals. Introductions already inserted
by ingest stay. The one repair case: a participant whose introduction was
stripped because their earlier messages were compressed, and who spoke
again during the call while ingest still saw them as introduced. Insert
a fresh snapshot before that new message.

Profile deltas from compression:

- Scalars (`preferred_name`, `gender`, `location`, `timezone`,
  `occupation`) overwrite only when a non-empty replacement is stated.
  Compression never clears a scalar. Empty or null scalars are rejected.
- Interests, facts, and per-capability preferences append with
  case-insensitive deduplication. Legacy web-search preference keys
  canonicalize to the web-search capability key.
- Explicit agent profile edits may replace or clear fields. Compression
  deltas use append keys and cannot accidentally replace a list.

Redaction follows [[design/prompts/summarizer|the summarizer prompt]]:
emails, phones, street addresses, card or IBAN numbers, passwords, and
secret tokens become `[REDACTED]` in summary prose and are omitted from
structured profile fields. URLs and task-critical identifiers stay
verbatim in the narrative.

## Summarizer envelope

One LLM call per run returns JSON: `summary`, `topics`, and
`profile_updates` keyed by user id. Validation is one parse plus a
schema check; any deviation fails the run. The prompt text is
[[design/prompts/summarizer|summarizer prompt]].

### Skill names in task results

`participants` is the sorted set of `user_id`s on `user` messages in the
chunk. New compressions take capability tags carried on `task_result`
messages for success and failure, limited to `retrieve_information`,
`schedule_work`, `create_picture`, `manage_scheduled_jobs`,
`manage_user_data`, and `recall_history`. A legacy `Tools used:` clause
still in the live window is still read and unioned with those tags.
Grounded-delivery prompt text is not parsed for tags. Clarification,
`requested_work`, and reminder fire (`deliver_stored_message`) contribute
none. Summary rows already stored are left unchanged. Recall treats
capability tags as a soft filter.

## Summary store

Evicted summaries are embedded and written to one collection per chat,
named `<collection_prefix><chat_id>` (`collection_prefix` from
`mind.memory.summary_store`). The collection is created on first
successful write. Search of a missing or empty collection returns no
hits and does not create a collection. No search accepts another chat's
collection name.

Inline summaries are not mirrored. The store holds only what has left
the inline list.

Each record uses a deterministic id
`sha256(chat_id, snapshot_ts, chunk_start_message_id, chunk_end_message_id)`,
so a retry in the same process overwrites rather than duplicates. The
embedded document is the redacted narrative. Metadata keeps
`compressed_at` (numeric), `content_from_ts` and `content_to_ts`
(ISO-8601 strings), and comma-joined `skills` and `topics`.
`participants` and `created_at` are not stored.

### Outbox flush

Once per maintenance tick, for each conversation with a non-empty
outbox, in FIFO order: embed the pending documents, persist them, then
drop those entries from the outbox. On embedding or store failure, keep
the entries and retry next tick. Compression has already succeeded.

If one chat's outbox depth exceeds `outbox_health_threshold`, log an
operator warning. Do not drop entries.

A summary evicted but not yet flushed is invisible to recall for at most
one tick. That lag is accepted.

### Restart and orphans

The conversation stash is written only on graceful shutdown, restored on
the next startup, and the Redis key is deleted immediately after a
successful restore. Corrupt JSON or an unrecognized legacy system-message
prefix fails the restore and leaves the key in place.

An ungraceful stop writes no stash, so in-memory dialogue and outbox
entries since the previous boot are lost. A Chroma row whose document or
embedding is incomplete, and which is not backed by a restored outbox
entry, is deleted at startup. A later compression of the same dialogue
mints a new id; it does not resurrect the lost outbox entry.

Within one process, a flush that landed in Chroma but reported failure
is repaired by the deterministic id on retry, while the outbox entry is
still in memory. That repair does not cross an abnormal termination.

## Recall path

Recall is a private agent skill (`recall_conversation`), included in
skill selection and omitted from the chat capabilities list. Explicit
requests to revisit earlier discussion that is not already in the recent
visible exchange route to the agent. Ordinary turns stay on chat and do
not query the store.

The tool embeds the query and searches only
`<collection_prefix><chat_id>`. It does not read inline summaries or the
outbox. Optional filters:

- `from_ts` / `to_ts` — ISO-8601 timestamp, or a bare `YYYY-MM-DD`
  normalized to inclusive UTC day start (`00:00:00+00:00`) for `from_ts`
  and day end (`23:59:59.999999+00:00`) for `to_ts`. Naive timestamps are
  UTC. A hit must overlap `[content_from_ts, content_to_ts]`. A missing
  or unparseable stored timestamp is excluded while a bound is active.
  A malformed bound, or `from_ts > to_ts`, fails the tool call so the
  executor can correct it.
- `topics` — case-insensitive substring; multiple topics match with OR.
- `skills` — case-insensitive token equality; multiple skills match with
  OR.
- Distinct dimensions combine with AND. Blank dimensions are inactive.
- `k` defaults to 5 and is bounded to 1..20. Candidates stay in
  similarity order; the top `k` matches are then ordered by
  `content_from_ts` ascending.

Period, topic, and skill predicates run after retrieval. They are not
Chroma range or substring clauses on ISO-8601 strings or comma-joined
metadata. `participants`, `created_at`, and `compressed_at` are not
filters.

Matches are delivered as chronological
`[Archived summary · YYYY-MM-DD — YYYY-MM-DD]` blocks through grounded
delivery, positioned before every inline `[Summary · ...]` block, and
may be combined with the current chat. Verified blocks replace
unverified finish prose. Zero matches is a successful empty search: the
reply uses only inline summaries and visible messages already in the
chat, or says naturally that the topic is not recalled. A finish with
no successful search is a transient safe failure. Claim wording and
prohibitions are [[design/agent-grounded-outcomes|grounded outcomes]].

Retrieved summaries stay in the task-result message until a later
compression. They are not reinserted as `kind="summary"`. An in-process
cache of recalled ids is out of scope.

Confirmed personal-data erasure drops the private chat's collection
(`<collection_prefix><user_id>`) and leaves group-chat collections.
That contract is [[specs/privacy-and-user-data|privacy and user data]].

## Security

- Isolation is the collection name. Recall and flush never take a
  cross-chat collection. See [[design/decisions/ADR-001-users-isolation|ADR-001]].
- Summaries are derived and redacted. Query text and match identifiers
  are debug logs only. See [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]].
- User-visible recall text does not name skills, tools, or storage.
  See [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]].
- The Chroma directory is expected to sit on a volume-encrypted disk.
  Document encrypt/decrypt hooks default to identity. Embeddings stay
  unencrypted so retrieval works.

## Maintenance loop

One loop, base period `mind.maintenance.tick_minutes`. On each tick:

- compress conversations — every tick;
- flush the summary outbox — every tick, independently of compression;
- reconcile active scheduled jobs — every 24 ticks.

Sub-routine periods are integer multiples of the base tick. Startup runs
the one-shot job reconciliation after stash restore. Shutdown cancels
the loop.

## Code map

| Concern | Location |
|---------|----------|
| Kinds, counters, introductions, stash, commit | `yoda/mind/memory/` |
| Window selection | `yoda/mind/memory/compression_core.py` |
| Apply orchestration and the tick loop | `yoda/mind/maintenance.py` |
| Summarizer and profile deltas | `yoda/mind/memory/summarizer.py` |
| Embeddings and per-chat collections | `yoda/mind/memory/` |
| Recall skill and grounded delivery | `yoda/mind/agent/` |
| Summarizer prompt | `doc/design/prompts/summarizer.md` |
| External contract | `doc/specs/conversation-memory.md` |
