---
name: run-task
description: >-
  Runs one backlog task through the adaptive skill pipeline
  (create-requirements → [create-design → [create-plan →]] implement-task →
  review-task → close-task), one fresh subagent per phase, routing XS and
  linear S tasks onto fast tracks automatically. Use when the user asks to
  run, deliver, or take a task end to end, turnkey, or "под ключ", or names
  run-task with a task folder or TASK-NNN. Do not use when the user names a
  single phase skill.
---

# Run Task

Dispatch one backlog task through the phase skills using **one fresh cold subagent per phase**. This dispatcher never writes requirements, design, plans, code, or reviews itself — it initializes missing stub files if needed, routes across adaptive tracks (`XS` fast-track, `S` direct, `Full`), enforces structural gates, stops **only** on genuine blocking / observable questions, and forwards settled decisions cleanly.

| Phase | Skill | When it runs |
|-------|-------|--------------|
| Requirements | [create-requirements](../create-requirements/SKILL.md) | Always |
| Design | [create-design](../create-design/SKILL.md) | `S`, `M`, `L` (skipped when `requirements` sizes task as `XS` with `## System impact`) |
| Plan | [create-plan](../create-plan/SKILL.md) | `M`, `L`, or `S` with `plan_needed: yes` (skipped when `design.md` has `plan_needed: no`) |
| Implement | [implement-task](../implement-task/SKILL.md) | Always |
| Review | [review-task](../review-task/SKILL.md) | Always (records `verdict: waived` if user explicitly waived review) |
| Close | [close-task](../close-task/SKILL.md) | After `review-task` passes |

Vault layout: [doc/AGENTS.md](../../../doc/AGENTS.md). IODA and tests: [AGENTS.md](../../../AGENTS.md).

## Input (resolve first)

| Input | Resolution |
|-------|------------|
| Path to task folder or any file inside it | That `doc/backlog/TASK-NNN-*/` folder |
| Task id (`TASK-007`, `007`, `7`) | `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask. Never browse `doc/backlog/archive/`.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

## When not to use

- The user named one specific phase skill (run that skill directly) or asked to explore an unshaped idea (`explore-task`).
- An epic has no decomposition yet (`create-epic`).
- If the user asks to run *through* a named phase (e.g. «до дизайна включительно»), run the chain only up to that phase and stop.

## Prerequisites & auto-stub setup

1. **`task.md` exists and is filled** (not a blank template stub). If `task.md` is a stub, stop and advise filling it or running **`explore-task`** first.
2. **Ensure sibling stubs exist:** if any of `requirements.md`, `design.md`, `plan.md`, or `review.md` is missing in the task folder, create the missing stub(s) matching [`doc/templates/new-task.md`](../../../doc/templates/new-task.md) before launching phase subagents — do **not** stop to ask the user for template files.
3. **Already-filled upstream artifacts:** if `requirements.md`, `design.md`, or `plan.md` is already filled when its phase is reached, ask once whether to **keep** existing filled artifacts (verify mechanical gate and continue from the next needed phase) or **rerun** them. When rerunning an upstream phase downshifts the track so `create-design` (`XS` fast-track) or `create-plan` (`plan_needed: no`) is skipped, reset any stale downstream `design.md` / `plan.md` back to its blank [`new-task.md`](../../../doc/templates/new-task.md) stub before spawning `implement-task`.
4. **Pre-implement tree check:** before spawning `implement-task`, run `git status`. Untracked/modified `*.md` under the current task folder (and active `doc/backlog/EPIC-{NNN}-*/` if epic member), plus in-progress edits to files listed in the task's `System impact` / `Stages` when resuming or entering a `verdict: fix` round, are expected. Any unrelated dirty path → stop and ask before spawning `implement-task`.

## Dispatcher rules

- Launch phases sequentially — never in parallel.
- Every new phase spawns a **brand-new** subagent (`Task` with `subagent_type="generalPurpose"`). Never `resume` a prior phase's subagent into the next phase.
- `resume` **only** the subagent that asked a `blocking` question, after the user answers.
- Never invent answers to `blocking` / `observable: yes` questions — show them verbatim and wait.
- Never pass prose summaries of earlier phases or diffs in the cold prompt. Forward **only**:
  1. **User-decision log** (verbatim user answers/confirmations)
  2. **Accepted internal assumptions & non-blocking items** (`observable: no` choices made by earlier phases so downstream cold agents stay aligned without reopening them)
- Never commit or push unless the user explicitly asked.

## Cold prompt

Send this exact prompt to each phase subagent (with the phase addendum from the table below):

```text
You are a cold agent. You have no prior conversation about this task.
Follow the skill at <absolute path to the phase SKILL.md> exactly (in cold mode: suppress conversational chat reports and return ONLY the block below).

Input: task folder <absolute task folder>
Workspace root: <absolute workspace root>

User decisions already made (binding — do not reopen):
- <verbatim decision, or "none">

Accepted internal assumptions & non-blocking items (observable: no — respect them, do not treat as blockers):
- <verbatim item, or "none">

Observable rule: any genuine ambiguity or choice between options that a Telegram user or bot operator can observe (`observable: yes`) MUST go into `questions.blocking` — never resolve an observable fork silently as an assumption. Internal engineering choices (`observable: no`) that respect IODA and coding_behavior.md SHOULD be decided directly and listed in `questions.assumptions` (and written into the artifact) without blocking.

Return ONLY this YAML block:
status: completed | blocked
size: <XS|S|M|L|XL or n/a>
plan_needed: <yes|no or n/a>
questions:
  blocking:
    - "<verbatim question, proposed FR patch, or unapproved ADR/master-design confirmation>"
  assumptions:
    - text: "<internal decision/assumption already written into the artifact>"
      where: "<artifact section>"
      affects: "<FR or decision ids>"
      observable: yes | no
  deferred:
    - text: "<non-blocking follow-up>"
      owner: "<design|plan|follow-up|execution>"
      blocking: yes | no
      affects: "<FR ids>"
      observable: yes | no
files:
  - <absolute paths written or updated>
gate: "<one sentence: artifact readiness; for design include plan_needed; for review include verdict & pytest; for close include task.md status, pytest freshness, & epic one-liner if epic member>"
```

Phase addenda (append only the matching row):

| Phase | Addendum |
|-------|----------|
| `implement-task`, `close-task` | Run pytest via `.venv/bin/python`. Do not push. Do not commit unless user decisions above explicitly requested commits. |
| `review-task` | Read-only on code and tests: write `review.md` only. Do not commit or change `task.md` status. |
| `implement-task` after `verdict: fix` | `review.md` has `verdict: fix`. Follow `implement-task` resume-after-review rules and fix open findings only. |

### What counts as `observable: yes` vs `observable: no`

- **`observable: yes` (stops the chain if ambiguous):** Telegram user-visible behavior, reply/warning semantics, confirmation flows, privacy/erasure guarantees (`ADR-000` / `ADR-004`); what user data/profiles/jobs/summaries are persisted, migrated, or deleted in Redis or ChromaDB (`external_contract`); `settings.json` keys/defaults; CLI flags/exit behavior; operator runbooks or admin notifications.
- **`observable: no` (does NOT stop the chain):** IODA class/method decomposition and naming (within IODA rules), private helpers, internal `ToolResult.output` strings not promised verbatim to end users, debug/exception log wording compliant with `ADR-000`, test file/fixture layout, and call ordering with identical observable postconditions.

## Questions & assumptions routing

| Pile | Dispatcher action |
|------|-------------------|
| `blocking` (or any `assumptions` item with `observable: yes`, or any in-task `deferred` item [`owner` ≠ `follow-up`] with `observable: yes` or `blocking: yes`) | **Stop.** Present verbatim to the user (via `AskQuestion` when discrete options fit, otherwise in chat). On user reply, append to **User-decision log** and `resume` the **same** subagent. |
| `assumptions` with `observable: no` | **Continue without stopping.** Append verbatim to **Accepted internal assumptions & non-blocking items** so downstream phases stay consistent, and include in the final report. |
| `deferred` with `blocking: no` (`owner: follow-up` out-of-scope proposals, or in-task items with `observable: no`, owner, and FR ids) | **Continue without stopping.** Forward in-task items in **Accepted internal assumptions & non-blocking items**; collect `owner: follow-up` items for the final report. |

**Requirements gap found during `create-design`:** if `create-design` proposes an FR patch in `blocking`, show it to the user; once confirmed, `resume` that same `create-design` agent with permission to update `requirements.md` and finish `design.md`.

## Track routing & mechanical gates

Check structure only — do not re-judge prose quality in the dispatcher:

1. **After `create-requirements`:**
   - Gate: `status: completed`, `blocking` clear, `requirements.md` has `### FR-` headings and no `Criterion 1`.
   - Route by `size`:
     - **`XL`** → stop and report advice to run **`create-epic`**.
     - **`XS`** when `task.md` has `size: XS` **and** `requirements.md` has `## System impact` → **skip `create-design` and `create-plan`**, go to **`implement-task`**.
     - **Otherwise** (`S`, `M`, `L`, or `XS` without `## System impact`) → go to **`create-design`**.
2. **After `create-design`:**
   - Gate: `status: completed`, `blocking` clear, `design.md` has `## Interfaces` and concrete `## System impact` (no `<yoda/...>` or vague aggregates), `Open questions` is `None.` or accepted non-blocking items.
   - Route by `size` & `plan_needed` (in `design.md` frontmatter):
     - **`XL`** → stop and report advice to run **`create-epic`** using `design.md` as seed.
     - **`plan_needed: no`** → **skip `create-plan`**, go to **`implement-task`**.
     - **`plan_needed: yes`** (or omitted) → go to **`create-plan`**.
3. **After `create-plan`:**
   - Gate: `status: completed`, `blocking` clear, `plan.md` has `### Stage` steps and no `<paths>` / `<subject>` placeholders → go to **`implement-task`**.
4. **After `implement-task`:**
   - Gate: `status: completed`, `blocking` clear; if on Plan track, every `- [ ] **N.M**` step in `plan.md` Stages is `- [x]` → go to **`review-task`**.
5. **After `review-task`:**
   - `verdict` is `pass`, `pass-with-follow-ups`, or `waived` → go to **`close-task`**.
   - `verdict: fix` → spawn a **new** `implement-task` (with fix addendum), then a **new** `review-task`. Stop and show open findings if still `fix` after **2** fix rounds.
6. **After `close-task`:**
   - Gate: `task.md` frontmatter has `status: done`.

## Final report

When `close-task` finishes, report concisely:

1. Track executed (`XS` fast-track / `S` direct / `Full`) + phase gate results (and fix rounds, if any)
2. `task.md` status, `review.md` verdict, and `pytest` status
3. Internal assumptions (`observable: no`) auto-accepted along the run (one bullet each, for visibility)
4. Commits (yes/no) + any follow-up proposals from `close-task`
5. Epic status sentence from `close-task` (if epic member)

## Do not

- Answer an `observable: yes` or `blocking` question yourself
- Stop the pipeline on internal `observable: no` assumptions
- Edit code or fill artifact prose in the dispatcher (only initialize missing blank stubs from `new-task.md`)
- Browse or edit `doc/backlog/archive/`
