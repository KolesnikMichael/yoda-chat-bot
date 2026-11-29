---
name: implement-task
description: Executes a backlog task with safe git branch resolution, TDD red-green loop, IODA checklist, and Definition-of-Done close-out — supporting the full plan.md track (resumable via last_step), the S direct track (design.md with plan_needed=no), and the XS fast-track (requirements.md with System impact). Use when the user asks to implement, execute, continue, or resume a backlog task (TASK-NNN).
---

# Implement Task

Execute a backlog task cleanly against its active contract (`plan.md`, `design.md`, or `XS` `requirements.md`), enforcing safe git pre-flight, TDD (`red → green`), IODA boundaries, and close-out verification before handing off to **review-task**.

## Input (resolve first)

The user may pass **one** of:

| Input | Resolution |
|-------|------------|
| Path to `plan.md` / `design.md` / `requirements.md` | Task folder = parent directory |
| Path to task folder (e.g. `doc/backlog/TASK-007-skill-selection/`) | Task folder |
| Task id (`TASK-007`, `007`, `7`) or «Реализуй задачу N» | Find folder: `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask. Never resolve active work under `doc/backlog/archive/`.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

## Prerequisites & contract resolution

Read root [AGENTS.md](../../../AGENTS.md) (IODA + coding guidelines + `.venv/bin/python -m pytest`), [doc/AGENTS.md](../../../doc/AGENTS.md), and [coding_behavior.md](../../../coding_behavior.md).

Resolve the **active execution contract** in this exact order:

1. **Plan track (`Full`):** `plan.md` exists and has filled `### Stage` steps (no `<paths>` / `Short step name` stub placeholders) → execute `plan.md` step by step, loading `design.md` (`Interfaces`, `System impact`) and `requirements.md` as referenced.
2. **Design-direct track (`S-fast`):** `plan.md` is stub/absent, and `design.md` is filled with `plan_needed: no` in frontmatter and a concrete `## System impact` table → execute directly from `design.md` (`Interfaces`, `Key decisions`, `System impact`) + `requirements.md` (`FR-1…FR-N`).
3. **`XS` fast-track:** `plan.md` and `design.md` are stubs/absent, `task.md` has `size: XS`, and `requirements.md` is filled with a concrete `## System impact` table → execute directly from `requirements.md` (`FR-1…FR-N` + `## System impact`).
4. **Otherwise:** **STOP** and advise which upstream skill is needed (`create-requirements`, `create-design`, or `create-plan`).

## Phase 0 — Pre-flight

**Do not edit repository code** until pre-flight passes (unless the user explicitly waives a step).

### Step 1: Resolve branch & check working tree safely

1. **Resolve `<target_branch>` (epic takes precedence):**
   - **Epic member (`epic: EPIC-NNN` in `task.md`):** resolve from `doc/backlog/EPIC-NNN-*/epic.md` `## Delivery profile` (`plan.md` `branch:` stays empty):
     - `epic-branch` → single shared branch (`branch:` frontmatter / `Delivery profile`)
     - `trunk-based` → per-task branch pattern from `Delivery profile`
     - `sequential-branches` → branch from the decomposition table's `Branch`/`Checkpoint` column
   - **Standalone task:** use `plan.md` `branch:` if non-empty; otherwise `feat/<hyphenated-task-folder-name>` (replace any spaces in the folder name with `-`, e.g. `feat/TASK-024-admin-notify-critical-errors`). On the Plan track, write that value into `plan.md` `branch:`.

2. **Check `git status` and `git branch --show-current`:**
   - Untracked or modified `*.md` files under the **current task folder** (and active `doc/backlog/EPIC-NNN-*/` for epic members) are expected — ship them with the task commits.
   - If resuming on `<target_branch>`, in-progress edits to files listed in the task's `System impact` / `Stages` are also expected. Any **unrelated** dirty path → **STOP** and ask the user.
   - **Branch switch (never clobber an active task/epic branch):**
     - Already on `<target_branch>` → stay on it (do **not** run `git checkout main`).
     - `<target_branch>` already exists locally → `git checkout <target_branch>`.
     - `<target_branch>` does not exist yet → switch to `main`, fast-forward if a remote is configured and reachable (`git pull --ff-only` when online; if offline/no remote, note it and branch from local `main`), then `git checkout -b <target_branch>`.

### Step 2: Validate file inventory & baseline suite

- Confirm existing `edit` / `delete` / `rename` targets in `design.md#System impact` (or `requirements.md#System impact` on `XS`, or legacy `plan.md#Files & artifacts`) exist in the repo. If a target was renamed or moved unexpectedly — **STOP** and report.
- Run task-specific `Pre-flight` checks (if on Plan track) and confirm baseline tests pass:
  ```bash
  .venv/bin/python -m pytest
  ```
  *(Skip baseline pytest only when resuming after `review.md` `verdict: fix` where a failing test is part of the open finding, or when the user waives it.)*
- Set `task.md` `status: in-progress` (if `todo`) and `updated: <today>` (for epic members, also set `epic.md` `status: in-progress` if still `todo`).

## Phase 1 — Load execution state

- **If `review.md` has `verdict: fix`:** read `review.md` and address **only** `open` High/Medium findings (plus Low/Info if requested). Do not reopen finished unrelated work. When fixed and full `pytest` is green, advise running **review-task** again.
- **Plan track:** read `plan.md` (`Context to load`, `last_step`, `Stages`, `Definition of Done`), plus the referenced sections of `design.md` and `requirements.md`. Skip steps up to and including `last_step`.
- **`S-fast` / `XS` tracks:** load `requirements.md` (+ `design.md` on `S-fast`, and epic `Delivery profile` + master-design anchors if epic member) and target `yoda/` + `tests/` files. Order work cleanly: `Data/DTO → Core → Provider/Portal/API → Integration/Wiring → Docs`.

## Phase 2 — Execute with TDD & IODA discipline

### Step execution

- **Plan track:** for each unchecked step `N.M`:
  1. Touch only listed files; follow `Action` + linked `design.md` contracts.
  2. **TDD:** for behavioral changes, write the failing test first (`red`), then implement minimal code (`green`).
  3. Run `Verify`. Only when green: mark `- [x] **N.M**` and set `last_step: N.M` in `plan.md`.
  4. Run `**Checkpoint Stage N:**` at the end of each stage.
- **`S-fast` / `XS` tracks:** apply the same surgical TDD (`red → green`) slice by slice across `System impact`, touching only listed files.
- **Commits:** commit only when the user asked to commit (use atomic `feat(TASK-NNN): ...` subjects).

### IODA + coding-guideline checklist (every code change)

- Exactly one IODA category per class with proper naming (`*Core`, `*Provider`, `*Portal`, bare-noun Integration, DTO Data).
- Operations (`Core` / `Provider` / `Portal`) **never** import or call other Operations or Integrations; Integrations pass data as parameters.
- `@staticmethod` on stateless methods; explicit type hints everywhere; f-strings; fail-fast config/validation (no silent fallbacks); `logger.debug` for user data (`ADR-000`); `asyncio.gather()` for independent async Operations; side effects behind mockable API façades (`tests/fakes.py`).

### Verify failure

If verification fails and cannot be fixed within the current step/contract scope without breaking design invariants — **STOP**, leave the step unchecked, and report which check failed and why.

## Phase 3 — Close-out (handoff to `review-task`)

1. **Mandatory full suite & AC check:** verify every FR acceptance criterion in `requirements.md` is exercised by automated tests in `tests/` (plus any manual check noted), and run:
   ```bash
   .venv/bin/python -m pytest
   ```
   Never claim completion while `pytest` is red or an FR lacks test coverage.
2. **Self-check:** confirm IODA placement, coding guidelines, and that `Out of scope` items were not implemented.
3. **Update plan metadata (Plan track):** check off completed `- [x]` items in `plan.md#Definition of Done` and set `plan.md` `updated: <today>`. Do **not** set `task.md` `status: done` (`close-task` owns that after review).
4. **`implementation-notes.md` (only if needed):** create/append in the task folder **only** if a plan step had to be reworked, a workaround (`tech-debt: <condition>`) was introduced, implementation diverged from `design.md`, or a new **ADR candidate** emerged.

## Do not

- Run `git checkout main` when already on the resolved epic/task branch, or code directly on `main`
- Mark steps or DoD items `[x]` while tests fail
- Flip `task.md` to `status: done` or merge `Behavioral delta` into `doc/specs/` (both belong to `close-task`)
- Edit `requirements.md` or `design.md` without user confirmation
- Commit unless requested by the user

## Output

**Cold mode (`run-task`):** when invoked by the `run-task` cold prompt, omit conversational summaries and return **only** the structured block requested by that prompt.

**Interactive mode:** briefly report:

1. Task id, branch, and track executed (`Plan` (`last_step`), `S-fast`, or `XS`)
2. Full `pytest` result + FR test coverage confirmation
3. Any `implementation-notes.md` entries (divergences / tech-debt / ADR candidates)
4. Next skill: **`review-task`**
