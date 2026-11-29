---
id: TASK-012
doc: plan
updated: 2026-11-29
last_step: 
branch: 
---

# TASK-012: memory provider cache ownership — Implementation plan

← [[backlog/TASK-012-memory-provider-cache-ownership/task|Back to task]] | [[backlog/TASK-012-memory-provider-cache-ownership/requirements|Requirements]] | [[backlog/TASK-012-memory-provider-cache-ownership/design|Design]]

## Context to load

- [[backlog/TASK-012-memory-provider-cache-ownership/requirements|requirements]] — Behavioral delta (`None`), CRUD trio analysis, alternatives A–F, FR-1…FR-3
- [[backlog/TASK-012-memory-provider-cache-ownership/design|design]] — «Interfaces», «Key decisions» (Decisions 1–6), and «System impact»
- [[design/decisions/ADR-000-sensitive-data-persistence|ADR-000]] — stash durability boundary
- AGENTS.md (IODA + coding guidelines), coding_behavior.md
- `yoda/mind/memory/memory.py`, `yoda/mind/mind.py`, `yoda/mind/agent/tools/delete_user_data_tool.py`

## Pre-flight

- [ ] Working tree has no unrelated edits (`git status`; task/epic `*.md` docs are allowed)
- [ ] On feature branch `<branch from frontmatter>` (create from `main` on first start)
- [ ] Design Decisions 1–6 resolved in [[backlog/TASK-012-memory-provider-cache-ownership/design|design]]
- [ ] Baseline tests green: `.venv/bin/python -m pytest`

## Stages

### Stage 1: Provider cache internals

**Goal:** `MemoryProvider` registers mutated conversations under lock and enforces the chosen cache key/CRUD visibility contract.

- [ ] **1.1** Register-under-lock, cache key type, and CRUD visibility
  - Files: `yoda/mind/memory/memory.py`, `tests/test_memory_operation.py`
  - Action: Update `MemoryProvider` (`Provider`) per [[backlog/TASK-012-memory-provider-cache-ownership/design#Key decisions|Decisions 1–3, 6]] and [[backlog/TASK-012-memory-provider-cache-ownership/design#Interfaces|Interfaces]], keeping `save_conversation_stash` durability untouched (FR-2).
  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_memory_operation.py`
  - Commit: `refactor(TASK-012): 1.1 provider cache internals`

**Checkpoint Stage 1:** `.venv/bin/python -m pytest tests/test_memory_operation.py`

### Stage 2: Callers — Mind, tool, and fakes

**Goal:** `Mind`, `DeleteUserDataTool`, and test doubles use the clean cache contract with zero redundant save ceremony.

- [ ] **2.1** Mind cache API cleanup
  - Files: `yoda/mind/mind.py`
  - Action: Remove post-`append_*` save ceremony in `Mind` (`Integration`) and adapt `append_*` calls per [[backlog/TASK-012-memory-provider-cache-ownership/design#Decision 4: `append_*` signature|Decision 4]].
  - Verify: `.venv/bin/python -m pytest tests/test_mind_pipelines.py tests/test_mind_agent_pipeline.py`
  - Commit: `refactor(TASK-012): 2.1 mind cache API`

- [ ] **2.2** DeleteUserDataTool, fakes, and full suite
  - Files: `yoda/mind/agent/tools/delete_user_data_tool.py`, `tests/fakes.py`
  - Action: Align `DeleteUserDataTool` (`Tool port`) and `tests/fakes.py` with [[backlog/TASK-012-memory-provider-cache-ownership/design#Decision 5: GDPR in-memory drop|Decision 5]] and verify all compression/mind/agent suites pass.
  - Verify: `.venv/bin/python -m pytest`
  - Commit: `refactor(TASK-012): 2.2 callers and tests`

**Checkpoint Stage 2:** `.venv/bin/python -m pytest`

## FR coverage

| FR | Steps | Tests / check |
|----|-------|---------------|
| FR-1 | 1.1, 2.1 | `tests/test_memory_operation.py`, `tests/test_mind_pipelines.py` |
| FR-2 | 1.1, 2.2 | `tests/test_memory_operation.py` + full suite (no new stash writes) |
| FR-3 | 1.1, 2.2 | `design.md` contract + `DeleteUserDataTool` / fake tests |

## Rollback & risks

- Code-only: `git revert` (in-memory cache contract only; stash schema and Redis keys unchanged).

## Definition of Done

- [ ] All plan steps checked
- [ ] All FR acceptance criteria covered by tests and passing
- [ ] Full suite green: `.venv/bin/python -m pytest`
- [ ] IODA + coding guidelines (AGENTS.md) respected
