---
name: create-plan
description: Drafts a slim, non-duplicative doc/backlog task plan.md from requirements.md and design.md for M/L or multi-stage S tasks — step index, TDD Verify commands, resumption anchors, and FR coverage without copying design prose or tables. Use when the user asks to create or complete a plan, implementation steps, or pre-flight checklist for a backlog task; provides a plan path, task folder, or task id (TASK-NNN). Part of the adaptive flow task → requirements → design → plan → implementation → review → close.
---

# Create Plan

Produce a **slim, execution-ready `plan.md`** after `requirements.md` and `design.md` are filled.

The plan is a **compact execution index and resumption ledger**, not a second copy of `design.md`. Keep it tight (~80–150 lines): `design.md` owns architecture, signatures, decisions, and the canonical `System impact` file inventory; `plan.md` owns **step ordering, TDD `Verify` commands, stage checkpoints, `last_step` resumption, and FR-to-step mapping**.

*(Note: linear `XS` and `S` tasks with `plan_needed: no` skip this skill in `run-task`, but if the user invokes `create-plan` explicitly, produce the slim plan normally.)*

## Input (resolve first)

The user may pass **one** of:

| Input | Resolution |
|-------|------------|
| Path to `plan.md` | Task folder = parent directory |
| Path to task folder (e.g. `doc/backlog/TASK-007-skill-selection/`) | `plan.md`, `design.md`, `requirements.md`, `task.md` inside that folder |
| Task id (`TASK-007`, `007`, `7`) | Find folder: `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask. Never look in `doc/backlog/archive/` to resolve active tasks.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

## Prerequisites

1. **`task.md`** and **`requirements.md`** exist and are filled.
2. **`design.md`** exists and is execution-ready:
   - `Interfaces` and `Key decisions` concrete (no `Option A` / `Component A`)
   - `Open questions` = `None.` or accepted non-blocking items only
   - `System impact` lists concrete paths/classes with `IODA` categories and `Op`
   If `design.md` is a stub or has blocking open questions, **stop** and advise completing **create-design**.
3. If `plan.md` is missing in the resolved task folder, initialize it from the `plan` stub in [`doc/templates/new-task.md`](../../../doc/templates/new-task.md) before filling.

## Documentation map

Read [doc/AGENTS.md](../../../doc/AGENTS.md) for vault layout; root [AGENTS.md](../../../AGENTS.md) for IODA, coding guidelines, and `.venv/bin/python -m pytest`.

Per task folder (`doc/backlog/TASK-NNN-name/`):

| File | Role |
|------|------|
| `task.md`, `requirements.md`, `design.md` | **Input** — do not edit unless explicitly asked |
| `plan.md` | **Output** — fill or refine **this** file |

Broader context (read selectively):

- **Epic membership & Delivery profile:** if `task.md` has `epic: EPIC-NNN`, read `doc/backlog/EPIC-NNN-*/epic.md` (`## Delivery profile`). Respect `internal_compat` (if `none`, add no steps/shims for mid-epic states) vs `external_contract` (always keep merge-time upgrade/migration and rollback steps for persisted Redis/ChromaDB data).
- Relevant `doc/runbooks/*` or `ADR-*.md` linked from `design.md`.

## Workflow

```
- [ ] Task folder resolved; task.md, requirements.md, design.md read
- [ ] Design readiness & call-site completeness verified
- [ ] Concise Stages & atomic TDD steps drafted (referencing design#System impact & Interfaces)
- [ ] FR coverage, Rollback & risks, and implement-scoped DoD filled
- [ ] plan.md saved; frontmatter updated (updated date, branch rule)
```

### 1. Decompose into stages and lean TDD steps

- **Conventional Yoda stage order:** `Data/DTO → Core (pure logic) → Provider/Portal/API → Integration/Wiring → Docs/Runbooks`. Every stage must leave the repository in a green-test state (`**Checkpoint Stage N:**`).
- **Land tests and doc updates inline:** each step or stage **must** land the unit/integration tests and doc edits its own work calls for. **Do NOT add a boilerplate `Stage N: Test sweep & coverage`** that merely re-runs `pytest` on `Files: none`. Add a final integration stage **only** when cross-stage end-to-end wiring cannot be exercised in earlier stages.
- **Step structure (`- [ ] **N.M** Title`):**
  - `Files:` concrete file paths from `design.md#System impact` (every row in `System impact` — including any scheduled `doc/design/<subsystem>.md` protocol update — must be covered by at least one step; `doc/specs/*` is synced later by `close-task` from `Behavioral delta`).
  - `Action:` **1–3 concise sentences** naming the IODA category and linking to `[[design#Interfaces]]` / `[[design#Decision N]]`. **Never** paste method bodies, full doc copy, or multi-bullet test implementations already specified in `design.md` or `requirements.md`.
  - `Verify:` exact command. **TDD default:** behavioral steps write the failing test first (red), then implement (green) — e.g. `.venv/bin/python -m pytest tests/test_x.py -k test_y`.
  - `Commit:` `feat(TASK-NNN): N.M <subject>` (`fix`, `refactor`, `test`, `docs`, `chore` as appropriate).

### 2. Fill slim `plan.md` sections (no duplication!)

Match the slim `plan` template in [`doc/templates/new-task.md`](../../../doc/templates/new-task.md). **Omit** `Overview`, `Goal / Non-goals`, and any duplicated `Files & artifacts` table:

1. **Frontmatter:**
   ```yaml
   ---
   id: TASK-NNN
   doc: plan
   updated: YYYY-MM-DD
   last_step: 
   branch:                 # standalone: feat/TASK-NNN-slug; epic member: leave empty
   ---
   ```
2. **`## Context to load`** — explicit list of files `implement-task` must read (`requirements.md`, `design.md` `#Interfaces` & `#System impact`, `AGENTS.md`, `coding_behavior.md`, epic/ADRs if applicable, and target `yoda/` + `tests/` files).
3. **`## Pre-flight`** — concrete task-specific checks: clean unrelated `git status` (task/epic `.md` allowed), target branch rule (resolved from epic `Delivery profile` or standalone `branch:`), baseline `.venv/bin/python -m pytest` green, plus any task-specific env/key checks.
4. **`## Stages`** — `### Stage N: Name`, `- [ ] **N.M**` steps, and `**Checkpoint Stage N:**`. Include a `mermaid` stage graph **only** if stages branch in parallel (never for a linear `S1 → S2 → S3` chain).
5. **`## FR coverage`** — compact table `| FR | Steps | Tests / check |` covering every `FR-N`.
6. **`## Rollback & risks`** — write `- Code-only: git revert.` for pure code/config edits; add risk rows or state-cleanup commands **only** for real runtime hazards or irreversible Redis/ChromaDB writes.
7. **`## Definition of Done`** — **strictly items `implement-task` completes and checks off** (do NOT include `review.md` verdict or `task.md: status: done` here — those belong to `review-task` and `close-task`):
   - `- [ ] All plan steps checked`
   - `- [ ] All FR acceptance criteria covered by tests and passing`
   - `- [ ] Full suite green: .venv/bin/python -m pytest`
   - `- [ ] IODA + coding guidelines (AGENTS.md) respected`
   - *(plus any task-specific implementation deliverable, e.g. runbook updated)*

Keep the template back-link line (`← [[backlog/TASK-NNN-…/task|Back to task]] | …`).

## Do not

- Copy `Overview`, `Non-goals`, `System impact` tables, interface code blocks, or test prose from `requirements.md` / `design.md`
- Add a trailing `Test sweep & coverage` stage with `Files: none`
- Include `review.md` or `task.md: status: done` checkboxes in `plan.md#Definition of Done`
- Edit `task.md`, `requirements.md`, or `design.md` unless explicitly asked
- Browse `doc/backlog/archive/`
- Leave template placeholders (`<paths>`, `<subject>`, `test_x.py`) in the saved file

## Output

**Cold mode (`run-task`):** when invoked by the `run-task` cold prompt, omit conversational summaries and return **only** the structured block requested by that prompt.

**Interactive mode:** briefly report:

1. Task id, path to `plan.md`, and stage/step count
2. FR coverage (`N/N` FRs mapped; all `design#System impact` files assigned)
3. Any pre-flight notes or labeled internal assumptions
4. Next skill: **`implement-task`**
