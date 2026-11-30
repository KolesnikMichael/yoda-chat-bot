---
id: TASK-011
epic: EPIC-001
title: "inline summary excess rebalance"
status: done
priority: low
size: XS
created: 2026-06-18
updated: 2026-11-30
tags:
  - chat-context
---

# TASK-011: inline summary excess rebalance

## Description

Follow-up from [[backlog/TASK-006-compression-apply-and-size-trigger/task|TASK-006]] close-out.

Raise per-apply inline summary FIFO eviction in `Maintenance._run_compression_apply` from at most `1` to at most `2` oldest summaries per successful compression apply (`Alternative A`), so conversations holding more than `ChatCompressionSettings.max_summary_count` inline summaries self-heal at `-1` net excess per successful compression (`size` or `timeout`) while preserving `1:1` eviction at steady state (`count == max_summary_count`) and zero eviction on aborted runs. Fold in the post-eviction `chunk_start` index-shift fix on `user_introduction` refresh uncovered on the same eviction codepath.

## Context (as-built baseline)

- Both `"size"` and `"timeout"` compression triggers route through `Maintenance._run_compression_apply` in `yoda/mind/maintenance.py` (unified in [[backlog/TASK-007-timeout-trigger-wiring/task|TASK-007]]). Each successful run replaces the compressed slice with one new `InlineSummaryEnvelope` (`CompressionApplyCore.replace_chunk_with_summary`) and calls `CompressionApplyCore.evict_summaries_fifo(..., summaries_added=1)` (`to_evict = min(excess, summaries_added)`).
- When inline `kind == "summary"` count already exceeds `mind.memory.chat_compression.max_summary_count` (e.g. after lowering `max_summary_count` in `settings.json` and restoring stash), `+1` insert and `min(excess, 1)` eviction yields net `0`, trapping excess indefinitely.
- **Latent post-eviction index-shift bug on the same path:** `CompressionApplyCore.evict_summaries_fifo` (`yoda/mind/memory/compression_apply_core.py`) deletes `len(outbox_entries)` summary messages from the head of `working_copy.messages` (strictly before `chunk_start`), shifting the newly inserted summary to `chunk_start - len(outbox_entries)` and the kept live tail start to `chunk_start - len(outbox_entries) + 1`. `Maintenance._run_compression_apply` currently passes the unshifted `chunk_start` to `CompressionApplyCore.refresh_removed_users_on_copy`, skipping the first `len(outbox_entries)` live-tail messages during `user_introduction` refresh (`1` message today at cap; `2` messages when evicting `2` in excess). In `tests/test_compression_apply.py`, `assert_post_apply_invariant` masked this via `if index > tail_start:`, and `test_max_summary_count_eviction_records_history_and_outbox` did not call `assert_post_apply_invariant`.
- `Maintenance._tick_loop` runs `compress_conversations()` immediately before `flush_summary_outbox()` on every tick.

## Epic

Part of [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] — read the epic (decomposition, Delivery profile) and its master design first for cross-task context.

## Master design

- [[backlog/EPIC-001-chat-context-management/chat_context_management#Compression apply|chat_context_management#Compression apply]] — transformation steps 7–8 (FIFO eviction and `user_introduction` refresh)
- [[backlog/TASK-006-compression-apply-and-size-trigger/design#As-built notes (close-out reconciliation)|TASK-006 design#As-built notes]]

## Scope boundary

**In scope:**
- Raise per-apply FIFO eviction cap to `2` in `Maintenance._run_compression_apply` (`CompressionApplyCore.evict_summaries_fifo`), preserving `1:1` eviction at `count == max_summary_count` and draining excess by `-1` net inline summary per successful `"size"` or `"timeout"` compression apply (`k` successful applies converge `max_summary_count + k` → `max_summary_count`)
- Fix post-eviction `summary_insert_index` passed to `CompressionApplyCore.refresh_removed_users_on_copy` (`chunk_start - len(outbox_entries)`) so `user_introduction` refresh scans from the actual start of the kept live tail for any eviction count (`0`, `1`, `2`), and tighten `assert_post_apply_invariant` in `tests/test_compression_apply.py` so a missing `user_introduction` before a `user` message at `tail_start` fails unconditionally
- Unit and integration tests in `tests/test_compression_apply.py` (and `tests/test_maintenance.py` if needed): excess convergence (`5` inline summaries with `max_summary_count=3` converges to `3` in `2` successful applies with FIFO eviction order, `pending_vectorization` outbox entries, and `Chat.history` `compression` audit `evicted` records), steady-state `1:1` cap preservation, post-apply `user_introduction` invariant under `1`- and `2`-summary eviction (including a single-turn tail), and zero eviction on compression abort paths (no split / empty chunk / summariser failure)

**Out of scope:**
- Eviction-only / non-LLM maintenance rebalance pass (`Alternative B`) or new `Chat.history` event types
- Uncapped single-apply batch eviction of all excess summaries at once
- Any `settings.json`, Redis stash schema, or ChromaDB schema changes
- Enriching evicted `SummaryOutboxEntry` metadata (`InlineSummaryEnvelope` v2)
- Changing `CompressionCore` window selection, trigger predicates, or `flush_summary_outbox`

## Related documents

- [[backlog/TASK-011-inline-summary-excess-rebalance/requirements|requirements]] — requirements and acceptance criteria
- [[backlog/TASK-011-inline-summary-excess-rebalance/design|design]] — architectural solution (skipped on `XS` fast-track)
- [[backlog/TASK-011-inline-summary-excess-rebalance/plan|plan]] — implementation plan (skipped on `XS` fast-track)
- [[backlog/TASK-011-inline-summary-excess-rebalance/review|review]] — compliance gate (verdict + findings)
- [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] — epic decomposition, Delivery profile, and Behavioral delta

## Dependencies

- Depends on: [[backlog/TASK-006-compression-apply-and-size-trigger/task|TASK-006]]
- Blocks:

## Notes

Settled decisions from `explore-task` (2026-11-29 — binding for downstream pipeline phases):
- **Rebalance strategy (`observable: yes`):** **Alternative A (apply-coupled, cap 2 evictions per successful compression apply)**. Rejected Alternative B (eviction-only maintenance pass) and uncapped single-apply drain. Idle/low-volume chats without qualifying compression triggers retain existing inline summaries until compression triggers fire and summarization succeeds; aborted compression runs (`split is None`, empty chunk, summariser failure) MUST NOT evict inline summaries even when `summary_count > max_summary_count`.
- **Persisted state & operator contract (`external_contract`):** Zero changes to `settings.json` (`mind.memory.chat_compression.max_summary_count` and `outbox_health_threshold` unchanged), Redis stash schema, or ChromaDB schema. Evicted summaries continue to append as `SummaryOutboxEntry` to `Conversation.pending_vectorization` (at most `2` per apply, avoiding burst false-positives on `outbox_health_threshold`) and record in Redis `chats` `Chat.history` under the existing `{"event": "compression", "added": {...}, "evicted": [...]}` envelope.
- **Post-eviction index-shift fix (`in scope`):** Fold fixing `chunk_start - len(outbox_entries)` in `Maintenance._run_compression_apply` (and removing the `if index > tail_start:` blind spot in `tests/test_compression_apply.py::assert_post_apply_invariant`) directly into `TASK-011`.
- **`doc/specs/` & `Behavioral delta`:** Owned by `EPIC-001` (`integration_boundary: epic`). The pending `MODIFIED` `### Inline summary cap and FIFO eviction` block (`realized_by: TASK-011`, `synced: no`) in `doc/backlog/EPIC-001-chat-context-management/epic.md` targeting `doc/specs/conversation-memory.md` already matches Alternative A (*"within a bounded number of eligible maintenance cycles"* and *"Aborted compression runs MUST NOT evict inline summaries"*) — no `epic.md` patch needed; `close-task` merges it into `doc/specs/conversation-memory.md` and flips `synced: yes`.
- **Sizing & pipeline track:** Preliminary `size: XS` (`XS` fast-track: `create-requirements` with `## System impact` → `implement-task` → `review-task` → `close-task`). Existing `requirements.md` / `design.md` / `plan.md` contain pre-decision `Alternative A vs B` drafts — select **Rerun** from `create-requirements` when running `run-task TASK-011` so `requirements.md` is rewritten for `XS` and stale `design.md` / `plan.md` drafts are reset to stubs.
