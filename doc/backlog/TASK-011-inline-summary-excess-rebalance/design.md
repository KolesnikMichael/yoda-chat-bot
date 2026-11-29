---
id: TASK-011
doc: design
updated: 2026-11-29
plan_needed: yes
---

# TASK-011: inline summary excess rebalance — Design

← [[backlog/TASK-011-inline-summary-excess-rebalance/task|Back to task]] | [[backlog/TASK-011-inline-summary-excess-rebalance/requirements|Requirements]]

## Solution overview

**Not chosen yet** — implement [[backlog/TASK-011-inline-summary-excess-rebalance/requirements#Alternative A: Raise per-apply eviction cap (`summaries_added=2`)|Alternative A (`summaries_added=2`)]] (recommended default) or [[backlog/TASK-011-inline-summary-excess-rebalance/requirements#Alternative B: Eviction-only maintenance pass|Alternative B (eviction-only maintenance pass)]]. Fill this section after the decision.

## Architecture

```mermaid
flowchart TD
    subgraph today ["Current (TASK-006)"]
        A1[Successful apply] --> A2["+1 summary"]
        A2 --> A3["evict min(excess, 1)"]
    end
    subgraph altA ["Alternative A"]
        B1[Successful apply] --> B2["+1 summary"]
        B2 --> B3["evict min(excess, 2)"]
    end
    subgraph altB ["Alternative B"]
        C1[Maintenance tick] --> C2{count > max?}
        C2 -->|yes| C3[evict FIFO under lock]
        C2 -->|no| C4[skip]
        C1 --> C5[compress if trigger]
    end
```

## Key decisions

### Decision 1: Rebalance strategy

**Context:** [[backlog/TASK-011-inline-summary-excess-rebalance/requirements#Problem statement|Problem statement]] — excess stuck at `max + k` under `summaries_added=1` (FR-1, FR-2).
**Options:** Alternative A (cap=2) / Alternative B (eviction-only) / Alternative C (document only).
**Choice:** _TBD at design review._ (ADR candidate: no)

### Decision 2: Eviction burst limit (Alternative B only)

**Context:** Evicting all excess in one tick vs capped per tick (outbox / context cliff).
**Options:** Drain to `max` in one pass / cap at 2 per tick.
**Choice:** _TBD if Alternative B._ (ADR candidate: no)

## Interfaces

_To be filled after strategy choice. Likely touch points:_

- `yoda/mind/maintenance.py` — `summaries_added` constant and/or `_rebalance_inline_summaries`
- `yoda/mind/memory/compression_apply_core.py` — `evict_summaries_fifo` (reuse as-is for both alternatives)

## System impact

Canonical artifact inventory (used directly by `create-plan`, `implement-task`, and `review-task`).
<!-- Include a doc/design/<subsystem>.md row if a cross-cutting protocol changes; doc/specs/* is synced at close-task from Behavioral delta. -->

| Path / class | IODA | Op | Change | FR |
|--------------|------|----|--------|----|
| `yoda/mind/maintenance.py` — `Maintenance` | Integration | edit | raise per-apply eviction cap or wire eviction-only rebalance pass | FR-1, FR-2 |
| `tests/test_compression_apply.py` | Test | edit | excess convergence and steady-state 1:1 regression tests | FR-1, FR-2 |
| `tests/test_maintenance.py` | Test | edit | maintenance rebalance integration tests (if Alternative B) | FR-1, FR-2 |

Protocol docs (`doc/design/*`): none affected.

## Open questions

- [ ] Alternative A or B?
- [ ] If B: run rebalance before or after compression on the same tick?
- [ ] If B: new `Chat.history` event type (`summary_eviction`) vs piggyback on `compression`?
