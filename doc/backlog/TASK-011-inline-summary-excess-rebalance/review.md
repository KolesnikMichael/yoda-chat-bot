---
id: TASK-011
doc: review
updated: 2026-11-30
verdict: pass
pytest: pass
---

# TASK-011: inline summary excess rebalance — Review

← [[backlog/TASK-011-inline-summary-excess-rebalance/task|Back to task]] | [[backlog/TASK-011-inline-summary-excess-rebalance/requirements|Requirements]] | [[backlog/TASK-011-inline-summary-excess-rebalance/design|Design]] | [[backlog/TASK-011-inline-summary-excess-rebalance/plan|Plan]]

Filled by **review-task**. Handoff to **implement-task** (`verdict: fix`) or **close-task** (`pass` / `pass-with-follow-ups` / `waived`).

## Scope

- **Branch & diff:** `feat/EPIC-001-chat-context-management` (uncommitted working-tree changes; zero `TASK-011` commits yet). Three implementation/doc targets match `requirements.md#System impact` (`XS` fast-track, with `design.md` and `plan.md` reset to template stubs):
  - `yoda/mind/maintenance.py` (`Maintenance._run_compression_apply`): passes `summaries_added=2` to `CompressionApplyCore.evict_summaries_fifo` and `chunk_start - len(outbox_entries)` to `CompressionApplyCore.refresh_removed_users_on_copy`.
  - `tests/test_compression_apply.py`: removes the `if index > tail_start:` exemption in `assert_post_apply_invariant`, adds `assert_post_apply_invariant(live)` to `test_max_summary_count_eviction_records_history_and_outbox`, and adds 6 test functions (12 parametrized cases) covering excess convergence, steady-state `1:1` cap preservation, `<= 2` per-apply eviction cap, `0`/`1`/`2`-eviction summary-index shift on a single-turn tail, invariant rejection at `tail_start`, and abort paths.
  - `doc/backlog/EPIC-001-chat-context-management/chat_context_management.md`: reconciles `Chat.history` `evicted` notes, `max_summary_count` semantics, trigger-interaction prose, `user_introduction` refresh note, and transformation steps 7–8.
- **Contracts, `Behavioral delta`, & `doc/design/*`:** `requirements.md#Behavioral delta` delegates to `epic.md#Behavioral delta`; the pending `MODIFIED` `### Inline summary cap and FIFO eviction` block (`realized_by: TASK-011`, `synced: no`) matches as-built Alternative A behavior with zero leaked Python/DTO/IODA names. Protocol docs (`doc/design/*`) are unaffected. Out-of-scope items (`settings.json`, Redis stash schema, `InlineSummaryEnvelope`, `SummaryOutboxEntry`, ChromaDB schema, `CompressionCore`, `flush_summary_outbox`) are untouched.
- **IODA & `ADR-000`:** `Maintenance` remains pure Integration orchestration delegating sync state transforms to `CompressionApplyCore` and `MemoryCore`; explicit type annotations on all added test helpers/functions; debug-only compression logs and zero message-replica persistence outside the graceful-shutdown stash.
- **Test suite:** `.venv/bin/python -m pytest` — `794 passed` in `22.90s`.

## FR matrix

| FR | Code | Test | Status |
|----|------|------|--------|
| FR-1 | `yoda/mind/maintenance.py` — `Maintenance._run_compression_apply` (`summaries_added=2` via `CompressionApplyCore.evict_summaries_fifo`) | `tests/test_compression_apply.py::test_excess_summaries_converge_to_cap_over_two_applies` (`size`, `timeout`), `test_steady_state_cap_evicts_only_oldest_summary`, `test_max_summary_count_eviction_records_history_and_outbox`, `test_one_apply_evicts_at_most_two_summaries`, `test_aborted_compression_does_not_evict_excess_summaries` (`no_split`, `empty_chunk`, `intro_only_chunk`, `summariser_failure`) | pass |
| FR-2 | `yoda/mind/maintenance.py` — `Maintenance._run_compression_apply` (`chunk_start - len(outbox_entries)` passed to `CompressionApplyCore.refresh_removed_users_on_copy`) | `tests/test_compression_apply.py::test_refresh_index_follows_eviction_on_single_turn_tail` (`(0, 0)`, `(3, 1)`, `(4, 2)`), `test_assert_post_apply_invariant_rejects_user_at_tail_start`, `test_max_summary_count_eviction_records_history_and_outbox`, `test_excess_summaries_converge_to_cap_over_two_applies`, `test_steady_state_cap_evicts_only_oldest_summary` | pass |

## Findings

None.

## Follow-ups

None.

## History

| Date | Verdict | Note |
|------|---------|------|
| 2026-11-30 | pass | XS fast-track review passed: all FR-1 and FR-2 acceptance criteria verified in code and tests (`794 passed`), EPIC-001 Behavioral delta and master design aligned, IODA and ADR-000 compliant. |
