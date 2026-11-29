---
id: TASK-025
doc: plan
updated: 2026-11-29
last_step: 
branch: 
---

# TASK-025: carry tool substance into delivery — Implementation plan

← [[backlog/TASK-025-carry-tool-substance-into-delivery/task|Back to task]] | [[backlog/TASK-025-carry-tool-substance-into-delivery/requirements|Requirements]] | [[backlog/TASK-025-carry-tool-substance-into-delivery/design|Design]]

## Context to load

- [[backlog/TASK-025-carry-tool-substance-into-delivery/requirements|requirements]] — Behavioral delta and FR-1…FR-N
- [[backlog/TASK-025-carry-tool-substance-into-delivery/design|design]] — «Interfaces», «Key decisions», and «System impact» (canonical file inventory)
- AGENTS.md (IODA + coding guidelines), coding_behavior.md
- <!-- Target yoda/ and tests/ files, ADRs, runbooks — as needed -->

## Pre-flight

- [ ] Working tree has no unrelated edits (`git status`; task/epic `*.md` docs are allowed)
- [ ] On feature branch `<branch from frontmatter>` (create from `main` on first start)
- [ ] Baseline tests green: `.venv/bin/python -m pytest`

## Stages

### Stage 1: Name

**Goal:** verifiable slice that ends in a green suite.

- [ ] **1.1** Short step name
  - Files: <paths>
  - Action: 1–3 concise sentences citing IODA category + [[backlog/TASK-025-carry-tool-substance-into-delivery/design#Interfaces|Interfaces]] / [[backlog/TASK-025-carry-tool-substance-into-delivery/design#Decision 1: Name|Decision 1]] (do not paste method bodies or test code)
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_x.py -k test_y`
  - Commit: `feat(TASK-025): 1.1 <subject>`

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
