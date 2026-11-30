---
id: TASK-011
doc: requirements
updated: 2026-11-30
---

# TASK-011: inline summary excess rebalance — Requirements

← [[backlog/TASK-011-inline-summary-excess-rebalance/task|Back to task]]

## Context

Each successful size- or timeout-triggered compression inserts one inline summary and currently permits at most one FIFO eviction. That preserves the configured cap in steady state, but a conversation restored with more than `mind.memory.chat_compression.max_summary_count` summaries never reduces its excess because each run adds and evicts one.

The same path has a post-eviction index defect: removing summaries before the newly inserted summary shifts its position left, while participant-introduction refresh still scans from the pre-eviction index. The skipped live-tail prefix can therefore contain a participant's first retained user message without the required fresh introduction.

This horizontal EPIC-001 member changes no settings or persisted schemas. Its external behavior is already represented by the pending epic-owned inline-summary guarantee. Operators gain bounded convergence after lowering the cap; Telegram users retain correct profile context in the live tail.

## Behavioral delta

Owned by EPIC-001 — see [[backlog/EPIC-001-chat-context-management/epic#Behavioral delta|epic.md#Behavioral delta]].

## Task requirements

### FR-1: Rebalance excess summaries on successful compression

`Maintenance._run_compression_apply` MUST permit at most two oldest inline summaries to be evicted after inserting one new summary. This shared apply behavior MUST drain existing excess by one per successful size or timeout compression while preserving one-for-one FIFO eviction at the configured cap. Every eviction MUST continue to use the existing pending-vectorization and compression-audit contracts.

**Acceptance criteria:**
- [ ] With five inline summaries, `max_summary_count=3`, and enough compressible tail, two successful applies produce counts `4` then `3` for both `"size"` and `"timeout"` triggers.
- [ ] The convergence fixture evicts the oldest summaries in FIFO order; every evicted summary produces a matching `SummaryOutboxEntry` in `Conversation.pending_vectorization` and an ordered `Chat.history` `compression.evicted` record.
- [ ] At exactly `max_summary_count`, one successful apply inserts one summary, evicts only the single oldest summary, and leaves the count at the cap.
- [ ] A successful apply evicts no more than two summaries, so one apply reduces pre-existing excess by no more than one net summary.
- [ ] Abort paths for no split, an empty compressible chunk, and summariser failure leave inline summaries, `pending_vectorization`, and `Chat.history` unchanged.

### FR-2: Refresh introductions from the shifted summary position

After FIFO eviction, `Maintenance._run_compression_apply` MUST pass the actual post-eviction position of the newly inserted summary to `CompressionApplyCore.refresh_removed_users_on_copy`, so refresh scans the complete kept live tail.

**Acceptance criteria:**
- [ ] The summary position used for refresh is `chunk_start - len(outbox_entries)` for zero, one, and two FIFO evictions.
- [ ] Under both one- and two-summary eviction, each retained participant's first user message after the new summary is immediately preceded by a fresh `user_introduction`, including when the kept live tail is a single user turn.
- [ ] `Conversation.introduced_users` remains consistent with the refreshed live tail after each successful apply.
- [ ] `tests/test_compression_apply.py::assert_post_apply_invariant` fails whenever the first user message is at `tail_start` without an immediately preceding matching introduction; it has no index-based exemption.

## Constraints & assumptions

- **Constraint (IODA):** `Maintenance` remains the Integration orchestrator and delegates synchronous FIFO mutation and introduction placement to existing Core operations; no Operation may call another Operation.
- **Constraint (delivery horizons):** EPIC-001 has `internal_compat: none`, so no intermediate member-task deployment compatibility is required. Its `external_contract: migrate-on-merge` remains satisfied because this task changes no `settings.json`, Redis stash, `InlineSummaryEnvelope`, `SummaryOutboxEntry`, or ChromaDB schema.
- **Constraint:** Size and timeout triggers continue to use the same `_run_compression_apply` path and therefore receive identical rebalance and refresh behavior.
- **Constraint:** User-bearing message, profile, and summary content remains debug-only in logs.
- **Assumption (internal):** Keep `CompressionApplyCore.evict_summaries_fifo` and its `summaries_added` parameter unchanged; for this task the caller supplies `2` as the bounded eviction allowance rather than renaming or widening the Core interface.
- **Assumption (internal):** `len(outbox_entries)` is the authoritative shift because every returned entry corresponds to exactly one summary deleted before `chunk_start`.

## Out of scope

- Eviction-only maintenance without a successful summarisation run.
- Uncapped single-apply draining of all excess summaries.
- New `Chat.history` event types or enriched outbox metadata.
- Changes to compression windows, trigger predicates, or `flush_summary_outbox`.
- Changes to settings defaults or Redis/ChromaDB schemas.

## System impact

| Path / class | IODA | Op | Change | FR |
|--------------|------|----|--------|----|
| `yoda/mind/maintenance.py` — `Maintenance._run_compression_apply` | Integration | edit | Allow up to two FIFO evictions and shift the summary index used for introduction refresh by the actual eviction count | FR-1, FR-2 |
| `tests/test_compression_apply.py` | Test | edit | Cover excess convergence, FIFO outbox/audit behavior, steady state, abort paths, shifted refresh, and the strict post-apply invariant | FR-1, FR-2 |
| `doc/backlog/EPIC-001-chat-context-management/chat_context_management.md` — Compression apply | Documentation | edit | Reconcile transformation steps 7–8 with bounded two-summary eviction and the post-eviction summary position | FR-1, FR-2 |

Protocol docs (`doc/design/*`): none affected.
