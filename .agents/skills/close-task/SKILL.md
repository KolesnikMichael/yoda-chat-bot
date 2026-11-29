---
name: close-task
description: Closes a backlog task after review.md passes (or is waived) — smart pytest freshness check, harvests implementation-notes.md into design reconciliation, syncs Behavioral delta into doc/specs/ and affected protocol docs in doc/design/, creates confirmed ADRs, proposes follow-up tasks, flips task.md status to done, and runs the epic close-out check. Use when the user asks to close, finalize, wrap up, or run a postmortem for a backlog task (TASK-NNN).
---

# Close Task

Finalize an implemented and reviewed backlog task: confirm review gate & test freshness, turn execution lessons into durable artifacts (`design.md` reconciliation, `doc/specs/*.md` behavioral sync, live `doc/design/*.md` protocol sync, `ADR-NNN` files, follow-up proposals), flip `task.md` to `done`, and evaluate epic progress.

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
- [ ] Task design.md reconciled (if filled) & affected live doc/design/*.md protocol docs synced
- [ ] Behavioral delta merged into doc/specs/*.md (per integration_boundary; or epic delta checked)
- [ ] ADR candidates triaged; confirmed ADRs created in doc/design/decisions/
- [ ] Follow-up tasks / main.md notes proposed (incl. review.md Follow-ups)
- [ ] Statuses flipped (task.md status: done, updated: today)
- [ ] Epic close-out check completed (epic members only — incl. epic Behavioral delta & protocol distillation)
```

### 1. Harvest `implementation-notes.md` (if present)

Sort each entry into one bucket:
- **Design / protocol divergence** → update task `design.md` and any affected `doc/design/*.md` protocol doc in step 2
- **Behavioral divergence / newly discovered external effect** → reconcile `Behavioral delta` (or propose `epic.md#Behavioral delta` patch) in step 3
- **Cross-cutting epic divergence** → propose master-design patch (confirm with user before editing master `design.md`)
- **ADR candidate** → triage in step 4
- **Tech debt / deferred work** → fold into follow-up proposals in step 5
- **Plan-quality lesson** → surface in final report

### 2. Reconcile `design.md` & sync live `doc/design/*.md` protocols

- If `design.md` was filled (`S`/`M`/`L` tracks) and implementation diverged from it, update `design.md` (`Interfaces`, `Key decisions`, `System impact`, `updated: <today>`) so it reflects as-built reality. Skip if `design.md` remained a stub (`XS` fast-track) or already matches as-built code.
- **Check live cross-cutting protocol docs (`doc/design/*.md`):** inspect touched subsystems (`System impact`, `review.md` follow-ups, git diff) against live protocol documents in `doc/design/*.md` (e.g. `agent-two-phase-protocol.md`, `agent-grounded-outcomes.md`, `agent-skill-selection.md`, `agent-execution-constraints.md`, `agent-timezone-scheduling.md`, `prompts/summarizer.md`). If this task changed a documented protocol detail (phase contract, wire shape, precedence rule, code map) and the live `doc/design/*.md` file is still out of date, update it now and bump `updated: <today>`. Do **not** dump local task signatures or file tables into `doc/design/`.
- Never edit an epic's master `design.md` without explicit user confirmation.

### 3. Sync `Behavioral delta` into `doc/specs/<capability>.md`

Follow [`doc/AGENTS.md`](../../../doc/AGENTS.md#behavioral-specs--archival-lifecycle) strictly: `doc/specs/` contains **only current live system behavior** (zero task IDs, changelogs, or delta metadata; zero User Stories; **strictly zero Python class, method, DTO, or IODA layer names**).

- **Standalone task or vertical-slice epic member (`integration_boundary: task | checkpoint`):**
  1. Read `requirements.md#Behavioral delta`. If as-built behavior diverged from an approved `observable: yes` guarantee, confirm the reconciled delta with the user before merging.
  2. If `None (internal slice).` (or legacy pre-spec task with zero external behavioral change) → skip `doc/specs/` edits.
  3. Otherwise, apply every `### <Guarantee title>` block to its target `doc/specs/<capability>.md`:
     - **`ADDED`:** append `### <Guarantee title>` + normative `MUST`/`MUST NOT` prose + `#### Scenario:` blocks under `## Guarantees` (strip `- **Spec:**` and `- **Operation:**` lines; if `doc/specs/<capability>.md` is new, create it with frontmatter, `# <Title>`, `## Purpose`, and `## Guarantees`).
     - **`MODIFIED`:** replace the matching `### <Guarantee title>` section in `doc/specs/<capability>.md` with the updated block (strip delta metadata lines).
     - **`REMOVED`:** delete the matching `### <Guarantee title>` section from `doc/specs/<capability>.md` (ask before deleting a spec file that becomes empty).
     - Update `updated: <today>` in every touched `doc/specs/<capability>.md` frontmatter.
- **Horizontal epic member (`integration_boundary: epic`):**
  - If this task uncovered a **new unaccounted external behavioral effect** missing from `EPIC-NNN/epic.md#Behavioral delta` (e.g. `TASK-013`), propose a concrete patch to `epic.md#Behavioral delta` (confirm with the user before adding/editing guarantee prose in `epic.md`; in `run-task` cold mode use `questions.blocking`).
  - Merging `epic.md#Behavioral delta` into `doc/specs/` runs in **Step 7** below when either the epic **Milestone** is reached or **all member tasks are `done`**.

### 4. Triage & create confirmed ADRs

For any **ADR candidate** (flagged in `design.md` or `implementation-notes.md`):
- Recommend **accept** (cross-task/architectural reach) or **drop** (local detail already in `design.md`).
- Once accepted by the user (in interactive chat or via the `run-task` user-decision log), scan `doc/design/decisions/` for the next free 3-digit number (`ADR-NNN`) and create `doc/design/decisions/ADR-NNN-<hyphenated-slug>.md` directly following [`doc/templates/new-adr.md`](../../../doc/templates/new-adr.md) (`Context`, `Decision`, `Rejected options`, `Consequences`, `Related documents`). If user sign-off has not been given yet, propose the ADR title + summary for confirmation first rather than writing an unapproved architectural policy.

### 5. Propose follow-ups

Combine `review.md` **Follow-ups** and harvested tech-debt items:
- Substantial deferred work: propose `title | size | depends-on | rationale` (create the new `TASK-NNN` folder from [`new-task.md`](../../../doc/templates/new-task.md) only if the user asks).
- Small observations: offer one-liner additions to `doc/backlog/main.md` (`## Fix` / `## Add` / `## See`) — edit `main.md` only with user approval.

### 6. Flip statuses

- `task.md`: set `status: done` and `updated: <today>`.
- If `plan.md` was filled, leave executed step checkboxes and `last_step` intact (update `updated: <today>` only if touched).
- Obsidian Dataview tables in `epic.md` and `main.md` update automatically — do not hand-edit them.

### 7. Epic close-out check (`epic: EPIC-NNN` members only)

*(Note: flip `task.md` to `status: done` in Step 6 **before** running this check so the current task counts as `done`.)*

```bash
grep -lZ "^epic: EPIC-{NNN}" doc/backlog/*/task.md 2>/dev/null | xargs -0 -r grep -H "^status:"
```

- **Milestone task just finished** (per `epic.md` **Milestone**):
  - When `integration_boundary: epic`: for every block in `epic.md#Behavioral delta` with `synced: no` whose `realized_by` task(s) are all `done`, merge it into its target `doc/specs/<capability>.md` (`ADDED`/`MODIFIED`/`REMOVED`, stripping `Spec` / `Operation` / `realized_by` / `synced` metadata) and flip `- **synced:** no` → `- **synced:** yes` (plus `updated: <today>`) in `epic.md`.
  - Note that standalone user value is ready and offer merging the epic/checkpoint branch (per `epic.md` `Delivery profile`) if desired.
- **All member tasks `done`** (full epic close-out):
  1. **Sync remaining epic `Behavioral delta`:** when `integration_boundary: epic`, merge every remaining `synced: no` block in `epic.md#Behavioral delta` into `doc/specs/<capability>.md` and flip `synced: yes` in `epic.md` (confirm zero `synced: no` blocks remain).
  2. **Distill durable cross-cutting protocol (if any):** inspect the epic's master design (`EPIC-NNN/design.md` or linked master-design file). If it introduces a complex multi-component protocol (comparable to `agent-two-phase-protocol.md` / `agent-grounded-outcomes.md`) that is not yet in `doc/design/*.md` and must survive epic archival, propose creating `doc/design/<subsystem>.md` (confirm with the user before creating; once confirmed, distill only the durable protocol — leave task tables, migrations, and local signatures in the epic).
  3. Resolve/carry over master-design `Open questions`, harvest `epic.md` `Notes`, set `epic.md` `status: done` and `updated: <today>`, and propose merging into `main` (when using `epic-branch` / `sequential-branches`) and archiving the epic + member tasks together.
- **Otherwise** → report `X/N done` and name the next unblocked member task(s) from the epic's dependency graph.

Never merge, rebase, or delete git branches yourself unless explicitly asked.

## Do not

- Close while `review.md` `verdict` is empty or `fix`, or while `pytest` is red
- Re-run full `pytest` unnecessarily when `review.md` already has `pytest: pass` and no code/test/config files changed since `review.md`
- Re-audit FRs/IODA on a `pass` review
- Leak Python class/method/DTO/IODA names, User Stories, or changelog/delta metadata into `doc/specs/*.md`
- Edit epic master `design.md`, `doc/backlog/main.md`, or add unapproved guarantees to `epic.md#Behavioral delta` without user confirmation (flipping `synced: no → yes` on already-approved epic delta blocks during Milestone/epic sync is mechanical and allowed)
- Browse `doc/backlog/archive/`

## Output

**Cold mode (`run-task`):** when invoked by the `run-task` cold prompt, omit conversational summaries and return **only** the structured block requested by that prompt (place any proposed follow-up tasks/notes in `questions.deferred` with `owner: follow-up` and `blocking: no`; put unapproved ADR, master-design, new `epic.md#Behavioral delta` patch, or new `doc/design/<subsystem>.md` epic-distillation confirmations in `questions.blocking`; include `task.md` status, `pytest` freshness, `doc/specs/` sync status, and — for epic members — the 1-sentence epic progress/milestone/merge status inside `gate`).

**Interactive mode:** briefly report:

1. Task id, `review.md` verdict, and `pytest` freshness (`reused from review.md` or `re-ran green`)
2. Synced `doc/specs/*.md` & `doc/design/*.md` files, reconciled `design.md`, created/proposed `ADR-NNN` files, and follow-up proposals (if any)
3. `task.md` flipped to `done` + epic progress (`X/N done`, `epic.md#Behavioral delta` sync status, milestone/merge note, next unblocked task)
