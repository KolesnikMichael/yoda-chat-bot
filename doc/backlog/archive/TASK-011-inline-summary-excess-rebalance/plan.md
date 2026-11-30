---
id: TASK-011
doc: plan
updated: 2026-11-30
last_step: 
branch: 
---

# TASK-011: inline summary excess rebalance — Implementation plan

← [[backlog/TASK-011-inline-summary-excess-rebalance/task|Back to task]] | [[backlog/TASK-011-inline-summary-excess-rebalance/requirements|Requirements]] | [[backlog/TASK-011-inline-summary-excess-rebalance/design|Design]]

## Context to load

- [[backlog/TASK-011-inline-summary-excess-rebalance/requirements|requirements]] — Behavioral delta and FR-1…FR-N
- [[backlog/TASK-011-inline-summary-excess-rebalance/design|design]] — «Interfaces», «Key decisions», and «System impact» (canonical file inventory)
- AGENTS.md (IODA + coding guidelines), coding_behavior.md
- [[backlog/EPIC-001-chat-context-management/epic|EPIC-001]] + its master design — Delivery profile & cross-task anchors
- <!-- Target yoda/ and tests/ files, ADRs, runbooks — as needed -->

## Pre-flight

- [ ] Working tree has no unrelated edits (`git status`; task/epic `*.md` docs are allowed)
- [ ] On shared epic branch `feat/EPIC-001-chat-context-management` (resolve from epic `Delivery profile`; create from `main` only on the first task)
- [ ] Baseline tests green: `.venv/bin/python -m pytest`

## Stages

### Stage 1: Name

**Goal:** verifiable slice that ends in a green suite.

- [ ] **1.1** Short step name
  - Files: <paths>
  - Action: 1–3 concise sentences citing IODA category + [[backlog/TASK-011-inline-summary-excess-rebalance/design#Interfaces|Interfaces]] / [[backlog/TASK-011-inline-summary-excess-rebalance/design#Decision 1: Name|Decision 1]] (do not paste method bodies or test code)
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_x.py -k test_y`
  - Commit: `feat(TASK-011): 1.1 <subject>`

**Checkpoint Stage 1:** `.venv/bin/python -m pytest`

<!-- Land unit/integration tests and doc updates inside the stage that introduces the behavior. Add a final integration stage ONLY when cross-stage checks cannot run earlier. Add a Stage dependencies mermaid ONLY when stages branch in parallel. -->

## FR coverage

| FR | Steps | Tests / check |
|----|-------|---------------|
| FR-1 | 1.1 | `tests/test_x.py::test_y` |

## Rollback & risks

- Code-only: `git revert` (add persistent-state cleanup or non-trivial runtime risks only when applicable).

## Definition of Done

- [ ] All plan steps checked
- [ ] All FR acceptance criteria covered by tests and passing
- [ ] Full suite green: `.venv/bin/python -m pytest`
- [ ] IODA + coding guidelines (AGENTS.md) respected
