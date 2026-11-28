---
name: create-requirements
description: Drafts and fills doc/backlog task requirements.md from task.md, project docs, and targeted code, estimates preliminary task size, and enables the XS fast-track directly to implement-task. Use when the user asks to create or complete requirements, acceptance criteria, or FR sections for a backlog task; provides a requirements path, task folder, or task id (TASK-NNN). Part of the adaptive flow task → requirements → [design → [plan →]] implementation → review → close.
---

# Create Requirements

Produce a complete `requirements.md` for a backlog task from `task.md`, project documentation, and targeted code review, and assign an initial `size` (`XS`–`XL`) to route the task onto the right pipeline track.

## Input (resolve first)

The user may pass **one** of:

| Input | Resolution |
|-------|------------|
| Path to `requirements.md` | Task folder = parent directory |
| Path to task folder (e.g. `doc/backlog/TASK-007-skill-selection/`) | `requirements.md` and `task.md` inside that folder |
| Task id (`TASK-007`, `007`, `7`) | Find folder: `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask the user to clarify. Never look in `doc/backlog/archive/` to resolve active tasks.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

## Prerequisites

1. **`task.md`** exists and is filled (not a blank template stub). If `task.md` is missing or a stub, **stop** and ask the user to fill `task.md` (or run `explore-task` first).
2. If `requirements.md` is missing in the resolved task folder, initialize it from the `requirements` stub in [`doc/templates/new-task.md`](../../../doc/templates/new-task.md) before filling — do not stop to ask for the template.

## Documentation map

Read [doc/AGENTS.md](../../../doc/AGENTS.md) for vault layout; root [AGENTS.md](../../../AGENTS.md) for IODA and coding guidelines.

Per task folder (`doc/backlog/TASK-NNN-name/`):

| File | Role |
|------|------|
| `task.md` | **Input + size update** — read scope, dependencies, settled notes; update `size` (and `updated`) in frontmatter only |
| `requirements.md` | **Output** — fill or refine **this** file |
| `design.md`, `plan.md`, `review.md` | Do not edit unless explicitly asked (if `design.md` is already filled, align FRs and flag conflicts) |

Broader context (read selectively):

- **Epic membership:** if `task.md` has `epic: EPIC-NNN`, resolve active `doc/backlog/EPIC-NNN-*/` (`epic.md` + master-design sections in `task.md` `## Master design`). Do **not** browse `doc/backlog/archive/` (follow only a concrete live link if the epic was archived; prefer `doc/design/`). Stay strictly inside `## Scope boundary`.
- **Delivery profile (epic members):** read `epic.md` `## Delivery profile` and keep the two horizons separate:
  - **`internal_compat`** — state *between* member tasks. If `none`, do NOT add FRs/criteria for intermediate cross-task deploy states.
  - **`external_contract`** — obligation to already-deployed/persisted state at epic merge. ALWAYS in force: keep upgrade/migration safety for real Redis/ChromaDB data on first boot after merge.
- `doc/design/` and `doc/design/decisions/ADR-*.md` — when contracts, privacy (`ADR-000`), or grounded delivery (`ADR-004`) apply.
- Dependency tasks linked via `[[TASK-NNN]]` in `task.md`.

## Workflow

```
- [ ] Task folder resolved; task.md read (requirements.md initialized if missing)
- [ ] Relevant project docs & targeted code reviewed
- [ ] Blocking / observable questions asked; internal assumptions labeled
- [ ] Preliminary size estimated (XS | S | M | L | XL)
- [ ] requirements.md filled (+ System impact table if size = XS)
- [ ] Frontmatters updated (requirements.md updated; task.md size & updated)
```

### 1. Read originating task, docs, and targeted code

- Read `task.md` (`Description`, `Master design` / `Scope boundary`, `Dependencies`, `Notes`). Treat explicit decisions in `Notes` as settled user choices — do not re-ask them.
- Do not copy `task.md` prose verbatim into `requirements.md`; turn it into concise context and verifiable FRs.
- Inspect only the relevant `yoda/` modules and `tests/` needed to verify current behavior, extension points, and feasibility.

### 2. Clarify blocking / observable gaps

Surface genuine ambiguities before finalizing FRs (use `AskQuestion` in interactive sessions when discrete options exist):

- **Stop and ask** when `task.md` contradicts the code, multiple interpretations materially change FRs, or an **observable** surface is ambiguous (Telegram user-visible behavior/warnings/privacy, what persists or disappears in Redis/ChromaDB, `settings.json` keys/defaults, CLI/runbook contract).
- Internal non-observable details (`observable: no`) may be recorded as labeled **Assumptions** in `Constraints & assumptions` without blocking; in interactive mode you may also proceed with labeled assumptions after asking once.

### 3. Estimate preliminary task size

Assign initial `size` in `task.md` frontmatter (`create-design` refines it if `design` runs):

- **`XS`** — 1–2 production files, ≤2 FRs, single obvious IODA placement, no architectural trade-offs, and **no** persistent-state/schema migration (`Redis`, `ChromaDB`, `settings.json`). Eligible for the **`XS` fast-track** (skip `design` and `plan`, go straight to `implement-task`).
- **`S`** — up to ~6 files, ≤4 FRs, localized change. Proceeds to `create-design`.
- **`M`** — multiple IODA layers (`Data + Core + Provider/Portal + Integration`), 5–10 FRs.
- **`L`** — >10 FRs, non-trivial migration/persistence concern, or cross-subsystem change.
- **`XL`** — >15 FRs or multiple independent deliverables → stop per-task flow and advise `create-epic`.

### 4. Fill `requirements.md`

- **Context** — concise problem, stakeholders, and delivery horizon note (if epic member).
- **Functional requirements** — sequential `### FR-N: …` headings; imperative statement + `- [ ]` **testable**, pass/fail acceptance criteria naming observable outcomes (including negative/error paths where relevant).
- **Constraints & assumptions** — technical/IODA/ADR constraints and explicit labeled assumptions.
- **Out of scope** — explicit exclusions (deferred to sibling/follow-up tasks).
- **`## System impact` (`XS` fast-track ONLY):** when `size: XS`, append a concrete inventory table so `implement-task` and `review-task` have an exact file/IODA contract without `design.md`:
  ```markdown
  ## System impact

  | Path / class | IODA | Op | Change | FR |
  |--------------|------|----|--------|----|
  | `yoda/...` | Core / Provider / ... | edit | concise change | FR-1 |
  ```

Update frontmatter (`id`, `doc: requirements`, `updated: YYYY-MM-DD`) and keep the template back-link line (`← [[backlog/TASK-NNN-…/task|Back to task]]`). Update `size` and `updated` in `task.md` frontmatter (leave `task.md` body untouched unless asked).

## Do not

- Edit `design.md`, `plan.md`, or `review.md` unless explicitly asked
- Browse `doc/backlog/archive/`
- Duplicate long prose from `task.md`
- Invent untestable criteria or defensive criteria excluded by `internal_compat: none` (while never dropping `external_contract` upgrade safety)
- Leave template placeholders (`Criterion 1`, `Requirement name`) in `requirements.md`

## Output

**Cold mode (`run-task`):** when invoked by the `run-task` cold prompt, omit conversational summaries and return **only** the structured block requested by that prompt.

**Interactive mode:** briefly report:

1. Task id, path to `requirements.md`, and preliminary `size`
2. FR count + titles
3. Labeled assumptions or deferred design questions (if any)
4. Next skill by `size`:
   - `XS` (with `## System impact` filled) → **`implement-task`** (`design` and `plan` skipped)
   - `S`–`L` → **`create-design`**
   - `XL` → **`create-epic`**
