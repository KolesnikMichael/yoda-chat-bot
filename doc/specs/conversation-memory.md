---
title: "Conversation memory, profiles, and context compression"
updated: 2026-11-30
tags:
  - specs
  - memory
  - compression
---

# Conversation memory, profiles, and context compression

## Purpose

Defines how the bot maintains per-chat conversation context, injects and updates chat-scoped participant profiles, compresses older dialogue via size and quiet-period triggers without blocking live messages, bounds inline summary history via an externalized per-chat vector store, recalls those externalized summaries only when a user explicitly asks, and preserves active conversations across planned restarts.

## Guarantees

### Lazy participant profile introduction in active context

The system MUST maintain a structured profile per `(user, chat)` pair (preferred name, gender, location, timezone, occupation, interests, durable facts, and per-capability preferences) and MUST inject a non-visible profile snapshot immediately before a participant's first message in the active conversation tail. Subsequent messages from an already-introduced participant MUST NOT duplicate the profile snapshot until a compression cycle removes their compressed messages and refreshes introductions for participants still present in the remaining tail.

#### Scenario: First message from a participant injects their profile snapshot once
- **GIVEN** a participant has not yet spoken in the current live tail of a chat
- **WHEN** that participant sends two consecutive turns without an intervening compression
- **THEN** a single profile snapshot precedes their first turn and no second snapshot is inserted before their second turn

#### Scenario: Compression refreshes introductions only for active tail participants
- **GIVEN** participant A and participant B spoke in the older compressed window, and only participant A speaks again in the remaining live tail
- **WHEN** compression commits
- **THEN** participant A receives a refreshed profile snapshot (reflecting newly extracted profile updates) before their first remaining live-tail message, while participant B receives no snapshot until they speak again

### Dual-trigger inline conversation compression

The system MUST evaluate active conversations on each maintenance tick (`mind.maintenance.tick_minutes`) against two distinct compression triggers using only visible dialogue messages (user turns and outbound bot replies):
1. **Emergency size cutoff:** when visible message count exceeds `mind.memory.chat_compression.size_trigger_threshold`, the system MUST halve the conversation by visible message count (taking precedence if both triggers qualify) and shift the split forward so the kept live tail starts at a user message.
2. **Quiet-period timeout compression:** when visible message count exceeds twice `mind.memory.chat_compression.min_chunk_length`, new visible activity occurred since the last successful compression, and no visible message arrived for at least `mind.memory.chat_compression.quiet_runs_before_compression.{private|group}` maintenance ticks, the system MUST search backward behind at least `min_chunk_length` kept visible messages for an inter-message visible gap strictly greater than `quiet_runs_before_compression * gap_to_trigger_ratio` ticks, shifting the split forward so the kept live tail starts at a user message and aborting as a no-op if no such gap exists.

Non-visible internal context entries (participant profile snapshots, internal task-delivery notes, and existing inline summaries) MUST NOT count toward visible message thresholds or update the last-visible-activity timestamp on their own, whereas any outbound bot message sent to the chat (including a spoken reminder or scheduled task delivery) counts as a visible dialogue message. When a split shifts forward to the first user message of the kept live tail, any non-visible entries preceding that user message fall into the older window (with participant profile snapshots stripped before summarization and refreshed onto the kept live tail for active tail speakers). Existing inline summaries MUST NEVER be re-summarized; each compression run appends one new chronological summary block covering the compressed window's date range without blocking concurrent incoming messages, grafting any messages that arrived during summarization onto the post-compression tail, and recording a metadata-only `compression` event in chat audit history. If summarization fails or returns invalid output, the system MUST abort the compression run and leave the conversation unchanged.

#### Scenario: Emergency size cutoff halves an oversized active chat
- **GIVEN** a chat's visible message count exceeds `size_trigger_threshold` without a quiet pause
- **WHEN** the maintenance compression pass runs
- **THEN** the older half of visible dialogue is replaced by one dated inline summary block, the live tail begins at a user message, and chat audit history records the compression event metadata

#### Scenario: Quiet-period compression aligns to a natural silence gap
- **GIVEN** a chat has more than `2 * min_chunk_length` visible messages, contains an earlier pause longer than the derived gap threshold, and has been quiet for the configured number of private or group ticks
- **WHEN** the maintenance compression pass runs
- **THEN** messages before the pause are compressed into a new summary block placed after any prior summaries, while at least `min_chunk_length` recent visible messages remain verbatim in the live tail starting at a user message

#### Scenario: Quiet-period trigger does not re-compress an unchanged idle chat
- **GIVEN** a chat was already compressed and no new user message or outbound bot reply has occurred since that compression
- **WHEN** subsequent maintenance compression passes evaluate the chat
- **THEN** quiet-period compression is skipped as a no-op and existing inline summaries and live-tail messages remain unchanged

#### Scenario: Messages arriving during summarization are preserved
- **GIVEN** a compression snapshot has been taken and summarization is in flight
- **WHEN** a participant sends a new message before the summary commits
- **THEN** the commit preserves both the newly generated summary of the older chunk and the newly arrived message with consistent participant introductions and visible-message counts

### Durable profile extraction and sensitive-data redaction during compression

During each compression run, as well as explicit profile updates during task execution, the system MUST update participant profiles using only explicit durable evidence: scalar profile fields overwrite prior values only when a non-empty replacement is stated (compression MUST NOT clear existing fields), while interests, facts, and per-capability preferences append with case-insensitive deduplication (canonicalizing legacy web-search preference keys to the canonical web-search capability key). Summarized narratives MUST preserve URLs, identifiers, and task-critical numbers verbatim while replacing sensitive PII and secrets (e-mail addresses, phone numbers, street addresses, bank card/IBAN numbers, passwords, secret access tokens) with `[REDACTED]`. Structured profile updates MUST omit redactable items entirely rather than storing `[REDACTED]`.

#### Scenario: Durable facts and preferences are appended without duplicates
- **GIVEN** a participant already has an interest `"hiking"` in their chat profile and states a permanent move to `"Saint Petersburg"` plus a lasting weather-site preference during a compressed dialogue chunk
- **WHEN** compression commits
- **THEN** `"location"` updates to `"Saint Petersburg"`, `"hiking"` is not duplicated if mentioned again in another casing, and the lasting preference is appended under that participant's chat profile

#### Scenario: Sensitive credentials and contact details are redacted
- **GIVEN** a compressed chunk contains an e-mail address, a phone number, or a secret access token alongside a public URL
- **WHEN** summarization and profile extraction complete
- **THEN** the public URL remains intact in the summary narrative, sensitive values appear as `[REDACTED]` in the summary prose, and no redactable value or `[REDACTED]` token is written into structured profile fields

### Inline summary cap and FIFO eviction

The system MUST bound inline summaries in a conversation via `mind.memory.chat_compression.max_summary_count`. When a successful compression run at `max_summary_count` inserts one new inline summary, the system MUST atomically evict the oldest inline summary in FIFO order into the conversation's pending vectorization outbox. When a conversation already holds more than `max_summary_count` inline summaries (for example, after an operator lowers `max_summary_count`), the system MUST converge the inline summary count back down to at most `max_summary_count` within a bounded number of maintenance cycles, queuing every evicted summary in the pending vectorization outbox and recording each eviction in chat audit history. Aborted compression runs MUST NOT evict inline summaries.

#### Scenario: New summary at the inline cap evicts the oldest summary to the outbox
- **GIVEN** a conversation already holds `max_summary_count` inline summaries
- **WHEN** a compression run succeeds and inserts one new summary
- **THEN** the oldest inline summary is removed from the active conversation context and queued in the conversation's pending vectorization outbox while total inline summaries remain at `max_summary_count`

#### Scenario: Excess inline summaries after lowering the cap converge back to the cap
- **GIVEN** a conversation holds more inline summaries than `max_summary_count`
- **WHEN** a bounded number of eligible maintenance cycles complete
- **THEN** the excess oldest inline summaries are evicted in FIFO order into the pending vectorization outbox with audit records, and the remaining inline summary count is at most `max_summary_count`

### Per-chat summary store flush and startup recovery

On each maintenance tick, the system MUST embed queued outbox summaries and persist them into a chat-isolated vector collection (`<collection_prefix><chat_id>` under `mind.memory.summary_store`) using deterministic summary identifiers so same-process retries overwrite rather than duplicate records. Compression commits MUST succeed even when the embedding service or vector store is unreachable, retaining failed entries in the outbox for subsequent ticks and logging an operator warning whenever a chat's outbox depth exceeds `mind.memory.chat_compression.outbox_health_threshold`. Summaries still present inline MUST NOT be mirrored to the vector store. On startup after conversation stash restoration, the system MUST scan existing per-chat vector collections and delete incomplete or orphaned records that lack valid document/embedding data and are not backed by a restored pending outbox entry.

#### Scenario: Evicted summary flushes into the chat's isolated collection
- **GIVEN** a conversation has one or more evicted summaries queued in its outbox
- **WHEN** the maintenance outbox flush succeeds
- **THEN** the summaries are stored in that chat's vector collection and cleared from the conversation's pending outbox

#### Scenario: Embedding outage retains outbox entries and warns past threshold
- **GIVEN** a conversation's pending outbox exceeds `outbox_health_threshold` while the embedding endpoint is unavailable
- **WHEN** the maintenance outbox flush runs
- **THEN** an operator warning is logged, no outbox entries are lost, and live chat and compression continue normally

### Planned restart conversation checkpoint and schema upgrade

The system MUST checkpoint active conversations (including inline summaries, participant introduction state, activity counters, and pending vectorization outbox entries) to Redis strictly on graceful shutdown, and MUST restore and immediately delete that Redis checkpoint key on the next startup. Pre-existing older stash payloads MUST be upgraded automatically on startup, failing fast and leaving the Redis checkpoint key untouched for operator inspection if corrupt JSON or unrecognized system message prefixes are encountered. An ungraceful crash or kill without shutdown checkpointing loses uncheckpointed in-memory dialogue since the previous boot by design.

#### Scenario: Graceful restart preserves active conversations and deletes stash key
- **GIVEN** active conversations exist in memory when the bot stops gracefully
- **WHEN** the bot restarts cleanly
- **THEN** the conversations and pending outbox entries are restored into memory and the temporary Redis stash key is deleted immediately

#### Scenario: Unrecognized legacy stash record aborts restore non-destructively
- **GIVEN** the Redis conversation stash contains malformed JSON or an unknown legacy system message format
- **WHEN** startup attempts to restore the stash
- **THEN** restoration fails fast with an error log and leaves the Redis stash key intact rather than overwriting or deleting it

### On-demand recall of evicted conversation summaries

Ordinary conversational turns MUST reply from inline summaries and the recent live message tail without querying externalized summaries on every turn. When a user explicitly asks to recall or revisit earlier discussions not covered by the immediate recent exchange, the system MUST search only the current chat's externalized summary collection (`<collection_prefix><chat_id>`, supporting optional conversation time-range, topic, and capability filters). When matching externalized summaries are found, the system MUST situate them chronologically before any inline summaries using their conversation date ranges and ground its reply in those recalled summary narratives together with the current chat's inline summaries and recent dialogue. When no matching externalized summaries exist for the current chat, the system MUST answer strictly from the inline summaries and recent dialogue already present in the current chat (or state naturally that it does not recall if the information is absent there as well). Retrieved summaries MUST serve as context for the active turn and subsequent recent dialogue without being reinserted into the chronological inline summary list, and MUST NEVER access another chat's summary collection.

#### Scenario: Everyday conversation does not query externalized summaries
- **WHEN** a user sends a normal conversational message that does not ask to recall older forgotten discussions
- **THEN** the bot responds using inline context alone without querying the externalized summary store

#### Scenario: Explicit recall retrieves evicted summaries from the same chat only
- **GIVEN** older summaries from a chat have been evicted from inline context and flushed to that chat's summary collection, while another chat also holds flushed summaries
- **WHEN** a user in the first chat asks what was decided in that earlier conversation
- **THEN** the bot retrieves matching evicted summaries strictly from the first chat's collection, situates them chronologically before any inline summaries, answers using the recalled details alongside current chat context, and leaves the inline summary list order and count unchanged

#### Scenario: Empty externalized recall falls back to inline chat context without fabricating details
- **GIVEN** a chat has no matching externalized summaries in its summary collection (for example, when earlier dialogue is still held in inline summaries or was never discussed)
- **WHEN** a user asks to recall what was discussed earlier in that chat
- **THEN** the bot answers using only the current chat's inline summaries and recent messages if the topic is present there, or states naturally that it does not recall without inventing facts or exposing internal storage details
