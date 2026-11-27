---
name: run-task
description: >-
  Runs one backlog task through the full skill pipeline
  (create-requirements → create-design → create-plan → implement-task →
  review-task → close-task), one fresh subagent per phase. Use when the
  user asks to run, deliver, or take a task end to end, turnkey, or
  "под ключ", or names run-task with a task folder or TASK-NNN. Do not
  use when the user names a single phase skill.
---

# Run Task

Dispatch one backlog task through the phase skills. This skill does not write requirements, design, plan, code, or the review. Each phase is a **new** subagent that reads its own skill. The dispatcher only launches phases, applies the gates below, and carries **verbatim user decisions** forward.

Phase authority stays in the phase skill:

| Phase | Skill |
|-------|--------|
| Requirements | [create-requirements](../create-requirements/SKILL.md) |
| Design | [create-design](../create-design/SKILL.md) |
| Plan | [create-plan](../create-plan/SKILL.md) |
| Implement | [implement-task](../implement-task/SKILL.md) |
| Review | [review-task](../review-task/SKILL.md) |
| Close | [close-task](../close-task/SKILL.md) |

Vault layout: [doc/AGENTS.md](../../../doc/AGENTS.md). IODA and tests: [AGENTS.md](../../../AGENTS.md).

## Input (resolve first)

The user may pass **one** of:

| Input | Resolution |
|-------|------------|
| Path to the task folder | That folder |
| Path to `task.md` or any sibling artifact | Task folder = parent directory |
| Task id (`TASK-007`, `007`, `7`) | `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

Do not browse `doc/backlog/archive/`.

## When not to use

- The user named one phase skill. Run that skill, not this dispatcher.
- The epic has no filled `epic.md`. That is `create-epic`.
- The user wants to stop after a named phase. Run the chain only through that phase, then stop.

## Prerequisites

1. `task.md` exists and is filled (not a template stub). If it is a stub, stop.
2. `requirements.md`, `design.md`, `plan.md`, and `review.md` already exist in the folder. Phase skills fill them and do not create them. If one is missing, stop and ask the user for the template.
3. Before `implement-task`, run `git status`. Untracked or modified `*.md` under the task folder are expected. If `task.md` has `epic: EPIC-NNN`, the same applies to the active epic folder `doc/backlog/EPIC-{NNN}-*/`. Any other dirty path: stop and ask **before** spawning the implement agent.

## Dispatcher rules

- Launch phases in order. Never in parallel.
- A new phase is always a new subagent. Do not `resume` a previous phase's agent into the next phase.
- `resume` only the agent that asked, and only after the user answers **that** question.
- Do not answer a phase agent's question. Show it verbatim and wait.
- Do not put conclusions, FR summaries, design summaries, or diffs into the next prompt.
- State the dispatcher may carry: the **user-decision log** (verbatim) and the **accepted non-blocking list** (verbatim items the user already let through).
- Do not commit or push. A phase commits only when its own skill requires it.
- Pytest, branch checkout, and working-tree policy belong to `implement-task` and `close-task`. Forward only the user decisions that waive a specific pre-flight step.

Copy and track:

```
- [ ] Task folder resolved
- [ ] task.md filled; four artifact files present
- [ ] Requirements gated
- [ ] Design gated
- [ ] Plan gated
- [ ] Implement gated
- [ ] Review gated
- [ ] Close gated
- [ ] Report written
```

## Cold prompt

Send this text. Fill the brackets. Do not add a summary of earlier phases.

```text
You are a cold agent. You have no prior conversation about this task.
Follow the skill at <absolute path to the phase SKILL.md> exactly. Read it first and execute its workflow.

Input: task folder <absolute task folder>
Workspace root: <absolute workspace root>

User decisions already made, do not reopen them:
- <verbatim decision, or "none">

Accepted non-blocking items, do not expand scope and do not treat them as open blockers:
- <verbatim item, or "none">

Observable behavior outranks internal structure. A question, conflict, ambiguity, option, or doubt about behavior a Telegram user or the bot operator can observe is blocking. Put it in `blocking`. Do not record it as a labeled assumption or as a non-blocking deferred item. See the phase skill for its own stop rules; this rule only promotes observable items into `blocking`.

If the skill says to stop and ask the user, stop. Do not guess past a required stop. Do not use "ask once, then assume" inside this run: an assumption the user has not accepted is `blocking`.

Return only this block:
status: completed | blocked
size: <XS|S|M|L|XL or n/a>
questions:
  blocking:
    - "<verbatim question or proposed patch>"
  assumptions:
    - text: "<what you would assume>"
      where: "<section it would be written to>"
      affects: "<FR ids or decision ids>"
      observable: yes | no
  deferred:
    - text: "<item>"
      owner: "<design|plan|follow-up|execution>"
      blocking: yes | no
      affects: "<FR ids>"
      observable: yes | no
files:
  - <absolute paths written or updated>
gate: <one sentence: filled or still a stub; for review, the verdict; for close, task.md status>
```

Phase addenda, appended after the template, nothing else:

| Phase | Add |
|-------|-----|
| `implement-task`, `close-task` | Pytest via `.venv/bin/python`. Do not push. Do not commit unless your skill requires it. |
| `review-task` | Do not edit code or tests. Do not commit. Do not change `task.md` status. |
| `implement-task` after `verdict: fix` | `review.md` has `verdict: fix`. Follow that skill's resume-after-review section. Read the findings yourself. |

`observable: yes` means a Telegram user or the bot operator can tell the options apart. Surfaces: replies and skill copy, success or failure text, what remains or disappears (messages, profile, jobs, private chat, summary collection), Redis keys, Chroma collections, scheduled jobs, settings effects, startup or migration behavior, logs that contain user data. IODA category, private names, and test layout are `observable: no` unless they change one of those surfaces.

## Questions

Three piles. The phase skills define them. This skill only moves them.

| Pile | Meaning | Dispatcher |
|------|---------|------------|
| `blocking` | Phase skill says stop, or the item is observable | Show verbatim. Do not start the next phase. On the user's answer, `resume` the **same** agent. Append the answer to the user-decision log. |
| `assumptions` | Would have been a labeled assumption | Non-empty on `completed` still stops the chain. User accepts the list, or sends a correction. Accepted text is written by that same agent into the artifact section the phase skill names, then copied into the user-decision log. |
| `deferred` | Left in the artifact on purpose | Continue only when every item has `blocking: no`, an owner, and FR ids. Anything else is `blocking`. |

**Observable promotion.** After the return, any `assumptions` or `deferred` item with `observable: yes` is `blocking`, whatever the agent claimed. Two options that both satisfy the FRs and that a user or operator could tell apart are `blocking`. Show the item verbatim.

**Requirements gap found during design.** `create-design` must not edit `requirements.md` until the user confirms the patch. Show the proposed wording. After confirmation, `resume` the same design agent with permission to apply that patch. Do not start a new `create-requirements` for that patch.

**Design size.** `XS` or `XL` stops the chain. Show the agent's one-line advice (`XS`: user may skip the plan; `XL`: `create-epic`). Continue only on an explicit user choice. `S`–`M`–`L` proceed to `create-plan`.

**Already filled artifacts.** If `requirements.md` or `design.md` is already past a stub when its phase is next, ask: rerun the phase, or keep the file. On keep, run the mechanical gate for that file before the next phase. Do not rewrite it silently.

**Open questions already in `design.md`.** Before spawning `create-plan`, read only the **Open questions** section. `None.` passes. Every item marked non-blocking, with owner and FR ids, passes and is copied into the accepted non-blocking list. Any other text: show the section verbatim and do not spawn `create-plan`. The user answers; `resume` design, or spawn a new design agent if the previous one is gone.

## Gates

Check structure only. Do not read FR or design prose to judge quality. The next cold agent does that.

| After | Pass |
|-------|------|
| `create-requirements` | `status: completed`. Questions gate clear. File has `### FR-N` headings and no `Criterion 1`. |
| `create-design` | `status: completed`. Questions gate clear. Size is `S`, `M`, or `L` (or the user chose to continue). File has `## Architecture` and `## Interfaces`. **Open questions** is `None.` or only accepted non-blocking items. **System impact** names files or classes, not "mind changes". |
| `create-plan` | `status: completed`. Questions gate clear. No `<path/to/file>`, `Component A`, or `Option A`. |
| `implement-task` | `status: completed`. Every Stages checkbox is `- [x]`. |
| `review-task` | Frontmatter `verdict` is `pass`, `pass-with-follow-ups`, or `waived`. |
| `close-task` | `task.md` `status: done`. |

`verdict: fix` is not a failure of the dispatcher. Spawn a **new** `implement-task` with the fix addendum, then a **new** `review-task`. After two fix rounds, stop and show the open findings. Do not start a third round.

A phase that returns `blocked` for a reason other than questions (dirty tree, missing branch, red baseline, missing service) is shown verbatim. Record a waiver only after the user states it, then `resume` that same agent with the waiver in the user-decision log.

## Report

When close finishes, report:

- Phase, agent, gate result
- `task.md` status and `review.md` verdict
- Pytest result reported by the last phase that ran it
- Commits: yes or no, subjects if yes
- The close agent's one sentence on the epic (milestone, members still open, merge proposal). Do not re-check `epic.md` to rewrite that sentence.

## Do not

- Restate a phase skill's workflow or its checklists
- Invent answers to keep the chain moving
- Treat a labeled assumption as accepted because the artifact already contains it
- Demote an observable question into **Constraints & assumptions**, **Decisions made**, or a non-blocking **Open questions** bullet
- Edit the task folder. Phase agents write the artifacts. The dispatcher only reads gates.
- Create the four artifact files, tasks, or an epic
- Browse or edit `doc/backlog/archive/`
