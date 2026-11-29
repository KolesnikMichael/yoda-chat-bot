---
id: TASK-011
doc: plan
updated: 2026-11-29
last_step: 
branch: 
---

# TASK-011: inline summary excess rebalance — Implementation plan

← [[backlog/TASK-011-inline-summary-excess-rebalance/task|Back to task]] | [[backlog/TASK-011-inline-summary-excess-rebalance/requirements|Requirements]] | [[backlog/TASK-011-inline-summary-excess-rebalance/design|Design]]

## Context to load

- [[backlog/TASK-011-inline-summary-excess-rebalance/requirements|requirements]] — Behavioral delta pointer, problem statement, alternatives, FR-1…FR-2
- [[backlog/TASK-011-inline-summary-excess-rebalance/design|design]] — «Interfaces», «Key decisions», and «System impact» (must be finalized before implementation)
- [[backlog/TASK-006-compression-apply-and-size-trigger/design|TASK-006 design]] — eviction cap as-built notes
- [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] + [[backlog/EPIC-001-chat-context-management/chat_context_management#Compression apply|master design]] — Delivery profile & FIFO eviction step 7
- AGENTS.md (IODA + coding guidelines), coding_behavior.md
- `yoda/mind/maintenance.py`, `yoda/mind/memory/compression_apply_core.py`

## Pre-flight

- [ ] Working tree has no unrelated edits (`git status`; task/epic `*.md` docs are allowed)
- [ ] On shared epic branch `feat/EPIC-001-chat-context-management` (resolve from epic `Delivery profile`)
- [ ] Design Decision 1 resolved in [[backlog/TASK-011-inline-summary-excess-rebalance/design|design]]
- [ ] Baseline tests green: `.venv/bin/python -m pytest`

## Stages

### Stage 1: Implement chosen rebalance policy

**Goal:** excess inline summary counts converge back to `max_summary_count` while steady-state 1:1 eviction remains unchanged.

- [ ] **1.1** Apply rebalance policy and excess convergence tests
  - Files: `yoda/mind/maintenance.py`, `tests/test_compression_apply.py` (plus `tests/test_maintenance.py` if Alternative B)
  - Action: Implement `Maintenance` (`Integration`) rebalance policy per [[backlog/TASK-011-inline-summary-excess-rebalance/design#Decision 1: Rebalance strategy|Decision 1]] and [[backlog/TASK-011-inline-summary-excess-rebalance/design#Interfaces|Interfaces]] (Alternative A: `summaries_added=2`; Alternative B: eviction-only maintenance subroutine).
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_compression_apply.py -k excess`
  - Commit: `feat(TASK-011): 1.1 rebalance policy`

- [ ] **1.2** Steady-state and abort-path regression tests
  - Files: `tests/test_compression_apply.py`, `tests/test_maintenance.py`
  - Action: Verify `count == max` stays unchanged after one apply at cap and no eviction runs on abort paths, with outbox and audit entries matching FR-2.
  - Verify: `.venv/bin/python -m pytest tests/test_compression_apply.py tests/test_maintenance.py`
  - Commit: `test(TASK-011): 1.2 steady state and audit regression`

**Checkpoint Stage 1:** `.venv/bin/python -m pytest`

## FR coverage

| FR | Steps | Tests / check |
|----|-------|---------------|
| FR-1 | 1.1, 1.2 | `tests/test_compression_apply.py` excess & steady-state fixtures |
| FR-2 | 1.1, 1.2 | outbox + `Chat.history` eviction audit assertions |

## Rollback & risks

- Code-only: `git revert` on epic branch (in-memory logic only; no Redis/ChromaDB schema migration).
- **Risk (Alternative B tick ordering vs compression):** govern via [[backlog/TASK-011-inline-summary-excess-rebalance/design#Decision 2: Eviction burst limit (Alternative B only)|Decision 2]] and cover same-tick interaction in `tests/test_maintenance.py`.
- **Risk (FR-8 wording drift):** update master design note at close-out if Alternative B adds a dedicated audit event.

## Definition of Done

- [ ] All plan steps checked
- [ ] All FR acceptance criteria covered by tests and passing
- [ ] Full suite green: `.venv/bin/python -m pytest`
- [ ] IODA + coding guidelines (AGENTS.md) respected
