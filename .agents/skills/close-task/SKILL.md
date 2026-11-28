---
name: close-task
description: Closes a backlog task after review.md passes (or is waived) — smart pytest freshness check, harvests implementation-notes.md into design reconciliation, creates confirmed ADRs, proposes follow-up tasks, flips task.md status to done, and runs the epic close-out check. Use when the user asks to close, finalize, wrap up, or run a postmortem for a backlog task (TASK-NNN).
---

# Close Task

Finalize an implemented and reviewed backlog task: confirm review gate & test freshness, turn execution lessons into durable artifacts (`design.md` reconciliation, `ADR-NNN` files, follow-up proposals), flip `task.md` to `done`, and evaluate epic progress.

## Input (resolve first)

The user may pass **one** of:

| Input | Resolution |
|-------|------------|
| Path to task folder | `doc/backlog/TASK-NNN-*/` |
| Task id (`TASK-007`, `007`, `7`) | Find folder: `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask. Never resolve active work under `doc/backlog/archive/`.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

## Prerequisites & smart freshness check

Read root [AGENTS.md](../../../AGENTS.md) and [doc/AGENTS.md](../../../doc/AGENTS.md).

1. **`review.md` gate:** `verdict` in frontmatter must be `pass`, `pass-with-follow-ups`, or `waived`. If missing or `fix` — **stop** and advise running **review-task** (or setting `verdict: waived`). Do **not** re-audit FRs, IODA, or plan checkboxes on `pass` / `pass-with-follow-ups` (on `waived` or partial close, skim `plan.md` / `requirements.md` for unfinished items and carry them into follow-ups).
2. **Smart `pytest` freshness (no redundant full run):**
   - If `review.md` has `verdict` in `pass | pass-with-follow-ups`, `pytest: pass`, **and** no code/test/config files were modified after `review.md` was written:
     ```bash
     find yoda tests settings.json pyproject.toml -newer "<task-folder>/review.md" 2>/dev/null
     ```
     When that output is empty, **reuse `review.md`'s green run** without re-running `pytest`.
   - Otherwise (`verdict: waived` on non-docs work, `pytest` is `skipped`/empty/`fail`, or any file above is newer than `review.md`), run `.venv/bin/python -m pytest` (skip only for docs-only `waived` tasks with zero `yoda/`/`tests/` changes or when the user explicitly confirmed green in-session). If red — **stop** and advise **implement-task** → **review-task**.

## Workflow

```
- [ ] Task folder resolved; review.md gate & smart pytest freshness verified
- [ ] implementation-notes.md harvested (if present)
- [ ] Task design.md reconciled (if filled); epic master-design patch proposed if needed
- [ ] ADR candidates triaged; confirmed ADRs created in doc/design/decisions/
- [ ] Follow-up tasks / main.md notes proposed (incl. review.md Follow-ups)
- [ ] Statuses flipped (task.md status: done, updated: today)
- [ ] Epic close-out check completed (epic members only)
```

### 1. Harvest `implementation-notes.md` (if present)

Sort each entry into one bucket:
- **Design divergence** → update task `design.md` in step 2
- **Cross-cutting divergence** → propose master-design patch (confirm with user before editing master `design.md`)
- **ADR candidate** → triage in step 3
- **Tech debt / deferred work** → fold into follow-up proposals in step 4
- **Plan-quality lesson** → surface in final report

### 2. Reconcile `design.md`

- If `design.md` was filled (`S`/`M`/`L` tracks) and implementation diverged from it, update `design.md` (`Interfaces`, `Key decisions`, `System impact`, `updated: <today>`) so it reflects as-built reality. Skip if `design.md` remained a stub (`XS` fast-track) or already matches as-built code.
- Never edit an epic's master `design.md` without explicit user confirmation.

### 3. Triage & create confirmed ADRs

For any **ADR candidate** (flagged in `design.md` or `implementation-notes.md`):
- Recommend **accept** (cross-task/architectural reach) or **drop** (local detail already in `design.md`).
- Once accepted by the user (in interactive chat or via the `run-task` user-decision log), scan `doc/design/decisions/` for the next free 3-digit number (`ADR-NNN`) and create `doc/design/decisions/ADR-NNN-<hyphenated-slug>.md` directly following [`doc/templates/new-adr.md`](../../../doc/templates/new-adr.md) (`Context`, `Decision`, `Rejected options`, `Consequences`, `Related documents`). If user sign-off has not been given yet, propose the ADR title + summary for confirmation first rather than writing an unapproved architectural policy.

### 4. Propose follow-ups

Combine `review.md` **Follow-ups** and harvested tech-debt items:
- Substantial deferred work: propose `title | size | depends-on | rationale` (create the new `TASK-NNN` folder from [`new-task.md`](../../../doc/templates/new-task.md) only if the user asks).
- Small observations: offer one-liner additions to `doc/backlog/main.md` (`## Fix` / `## Add` / `## See`) — edit `main.md` only with user approval.

### 5. Flip statuses

- `task.md`: set `status: done` and `updated: <today>`.
- If `plan.md` was filled, leave executed step checkboxes and `last_step` intact (update `updated: <today>` only if touched).
- Obsidian Dataview tables in `epic.md` and `main.md` update automatically — do not hand-edit them.

### 6. Epic close-out check (`epic: EPIC-NNN` members only)

```bash
grep -lZ "^epic: EPIC-{NNN}" doc/backlog/*/task.md 2>/dev/null | xargs -0 -r grep -H "^status:"
```

- **Milestone task just finished** (per `epic.md` **Milestone**) → note that standalone user value is ready and offer merging the epic/checkpoint branch (per `epic.md` `Delivery profile`) if desired.
- **All member tasks `done`** → resolve/carry over master-design `Open questions`, harvest `epic.md` `Notes`, set `epic.md` `status: done` and `updated: <today>`, and propose merging into `main` (when using `epic-branch` / `sequential-branches`).
- **Otherwise** → report `X/N done` and name the next unblocked member task(s) from the epic's dependency graph.

Never merge, rebase, or delete git branches yourself unless explicitly asked.

## Do not

- Close while `review.md` `verdict` is empty or `fix`, or while `pytest` is red
- Re-run full `pytest` unnecessarily when `review.md` already has `pytest: pass` and no code/test/config files changed since `review.md`
- Re-audit FRs/IODA on a `pass` review
- Edit epic master `design.md` or `doc/backlog/main.md` without user confirmation
- Browse `doc/backlog/archive/`

## Output

**Cold mode (`run-task`):** when invoked by the `run-task` cold prompt, omit conversational summaries and return **only** the structured block requested by that prompt (place any proposed follow-up tasks/notes in `questions.deferred` with `owner: follow-up` and `blocking: no`; include `task.md` status, `pytest` freshness, and — for epic members — the 1-sentence epic progress/milestone/merge status inside `gate`).

**Interactive mode:** briefly report:

1. Task id, `review.md` verdict, and `pytest` freshness (`reused from review.md` or `re-ran green`)
2. Design updates, created/proposed `ADR-NNN` files, and follow-up proposals (if any)
3. `task.md` flipped to `done` + epic progress (`X/N done`, milestone/merge note, next unblocked task)
