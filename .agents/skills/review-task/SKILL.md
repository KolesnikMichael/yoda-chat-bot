---
name: review-task
description: Read-only compliance gate after implement-task — audits as-built diff against the active contract (plan.md, S-fast design.md, or XS requirements.md), FR acceptance criteria, and IODA rules, runs pytest, writes review.md (verdict + findings), and hands off to implement-task (fix) or close-task (pass). Use when the user asks to review, audit, gate, or check a backlog task (TASK-NNN).
---

# Review Task

Compliance gate between **implement-task** and **close-task**: verify the working tree matches the task's active contract (`plan.md`, `design.md`, or `XS` `requirements.md`), FR acceptance criteria, and IODA hard rules.

## Input (resolve first)

The user may pass **one** of:

| Input | Resolution |
|-------|------------|
| Path to task folder or `review.md` | Task folder (`doc/backlog/TASK-NNN-*/`) |
| Task id (`TASK-008`, `008`, `8`) or «проверь задачу N» | Find folder: `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask. Never resolve active work under `doc/backlog/archive/`.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

## Prerequisites & contract resolution

1. Read root [AGENTS.md](../../../AGENTS.md) (IODA + coding guidelines), [doc/AGENTS.md](../../../doc/AGENTS.md) (`doc/specs/` & `Behavioral delta` rules), and [coding_behavior.md](../../../coding_behavior.md).
2. Read `task.md` (`epic`, `Scope boundary`, `Notes`). If `task.md` has `epic: EPIC-NNN`, also read `doc/backlog/EPIC-NNN-*/epic.md` (`## Delivery profile`: `integration_boundary`, `internal_compat` vs `external_contract`; plus `## Behavioral delta`) and the master-design sections listed in `task.md` `## Master design`.
3. If `review.md` is missing in the task folder, initialize it from the `review` stub in [`doc/templates/new-task.md`](../../../doc/templates/new-task.md).
4. Resolve the **active contract** in order:
   - **Plan track (`Full`):** `plan.md` has filled `### Stage` steps (all `- [x]`, unless user asked for a mid-task review) + `design.md` (`Interfaces`, `Key decisions`, `System impact`) + `requirements.md` (`Behavioral delta` + `Task requirements` / legacy `Functional requirements`). *(For older tasks without `design#System impact` `Op`, fall back to `plan.md#Files & artifacts`.)*
   - **Design-direct track (`S-fast`):** `plan.md` is stub/absent, `design.md` is filled (`plan_needed: no`, concrete `Interfaces` + `System impact`) + `requirements.md`.
   - **`XS` fast-track:** `plan.md` and `design.md` are stubs/absent, `task.md` has `size: XS`, and `requirements.md` has `Behavioral delta` + `FR-N` + `## System impact`.
5. Read `implementation-notes.md` if present (known divergences / workarounds) and any live `doc/design/*.md` protocol doc touched or implicated by the diff.
6. **Read-only on code:** never edit production code, tests, `doc/specs/*`, or `task.md` status; write **only** `review.md`.

### Skip (`waived`)

Offer/apply `verdict: waived` only when the user explicitly asks to skip review, or when `size: XS` is docs-only with zero changes under `yoda/` or `tests/`. Write `review.md` with `verdict: waived`, `pytest: skipped` (or `pass`), a one-line reason, and `updated: <today>`.

## `review.md` contract

```yaml
---
id: TASK-NNN
doc: review
updated: YYYY-MM-DD
verdict: pass | pass-with-follow-ups | fix | waived
pytest: pass | fail | skipped
---
```

Sections:
- **Scope** — diff summary (branch, file count, key paths vs `System impact`)
- **FR matrix** — `| FR | Code | Test | Status |` (`pass` | `weak` | `gap`)
- **Findings** — `- [ ] **High/Medium/Low/Info** — path/symbol — why (FR/design/plan ref) — open | fixed`
- **Follow-ups** — Low/Info or user-waived Medium items carried to `close-task`
- **History** — append one row per review run (`Date | Verdict | Note`); never delete prior rows on re-review

## Workflow

```
- [ ] Task folder & active contract resolved (review.md initialized if missing)
- [ ] git status / git diff compared against System impact inventory & doc/design/* protocol sync
- [ ] FR matrix & Behavioral delta consistency audited (code + test strength per acceptance criterion)
- [ ] IODA hard rules, coding guidelines, design contracts, & Out-of-scope checked
- [ ] Full pytest executed (.venv/bin/python -m pytest)
- [ ] review.md written (verdict + pytest + Findings + History row)
```

### 1. Audit diff, FR coverage, `Behavioral delta`, IODA, and contracts

1. **Diff scope:** inspect uncommitted changes (`git status`, `git diff --stat`, plus untracked task files) **and** any commits already made for this task (`git log --grep="TASK-NNN" --stat` on shared epic branches, or `git diff --stat main...HEAD` on a dedicated standalone branch) so committed work is included without misattributing sibling epic commits. Flag missing planned files, unexpected out-of-scope edits, or accidental secret leaks.
2. **FR matrix & `Behavioral delta` alignment:**
   - Verify every `FR-N` in `requirements.md` against actual code and test assertions. Mark **`weak`** when behaviour exists roughly, but tests only cover happy-path or miss an explicit acceptance bullet (e.g. error/isolation/rollback case). Unwaived `gap` or High/core-FR `weak` requires `verdict: fix`.
   - Verify `requirements.md#Behavioral delta` (or `epic.md#Behavioral delta` blocks with `realized_by: TASK-NNN` when `integration_boundary: epic` — which remains authoritative even if a legacy `requirements.md` predates the `Owned by EPIC-NNN` line): confirm as-built observable behavior matches the declared `Guarantee` / `WHEN`/`THEN` scenarios, that observable changes were not mislabeled `None (internal slice).` (or omitted from `epic.md#Behavioral delta`), and that zero Python class/method/DTO/IODA names leaked into `Behavioral delta`. *(If a legacy standalone `requirements.md` predates `## Behavioral delta` altogether, do not fail `verdict: fix` solely for the missing section — carry any needed `doc/specs/` update as a `Follow-up` for `close-task`.)*
3. **IODA & guidelines:** verify single IODA category + naming (`*Core`, `*Provider`, `*Portal`), zero `Operation → Operation/Integration` dependencies, API façades at edges only, fail-fast validation, type hints, `@staticmethod`, and `logger.debug` on user data (`ADR-000`).
4. **Contracts, live `doc/design/*.md` protocols, & Out-of-scope:** verify `design.md` `Interfaces` / `Key decisions` (when present), confirm `Out of scope` items were not snuck in, and verify that any existing cross-cutting protocol doc in `doc/design/*.md` affected by the diff (or listed in `System impact`) was updated in step with the code.
5. **Tests:** run `.venv/bin/python -m pytest`. Red suite → `verdict: fix` and `pytest: fail`.

### 2. Classify severity & set verdict

| Severity | Examples | Blocks close? |
|----------|----------|---------------|
| **High** | IODA violation; missing FR behaviour; `ADR-000` leak; red `pytest` | Yes (`verdict: fix`) |
| **Medium** | Core FR test `weak` vs acceptance criteria; contract/`Behavioral delta` mismatch or internal-name leak; stale affected `doc/design/*.md` protocol doc | Yes unless waived (`verdict: fix`) |
| **Low / Info** | Minor style, doc polish, known deferred follow-up | No (`pass-with-follow-ups`) |

- `pass` → no open findings → hand off to **close-task**
- `pass-with-follow-ups` → only Low/Info (or user-waived Medium) → hand off to **close-task**
- `fix` → open High or unwaived Medium → hand off to **implement-task**, then re-run **review-task**

## Do not

- Edit production code, tests, `task.md`, or `epic.md`
- Re-read the entire vault or browse `doc/backlog/archive/`
- Mark an FR `pass` without naming the specific test(s) exercising it
- Call Bugbot / security-review unless the user explicitly asks

## Output

**Cold mode (`run-task`):** when invoked by the `run-task` cold prompt, omit conversational summaries and return **only** the structured block requested by that prompt.

**Interactive mode:** briefly report:

1. Task id, path to `review.md`, `verdict`, and `pytest` status
2. Open High/Medium findings count (or `None`)
3. Next skill: **`close-task`** (`pass` / `pass-with-follow-ups` / `waived`) or **`implement-task`** (`fix`)
