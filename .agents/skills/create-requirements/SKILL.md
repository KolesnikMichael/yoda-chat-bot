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
2. If `requirements.md` is missing in the resolved task folder — or is still an unfilled legacy stub (`Criterion 1` without `## Behavioral delta`) — initialize/refresh it from the `requirements` stub in [`doc/templates/new-task.md`](../../../doc/templates/new-task.md) before filling — do not stop to ask for the template.

## Documentation map

Read [doc/AGENTS.md](../../../doc/AGENTS.md) for vault layout; root [AGENTS.md](../../../AGENTS.md) for IODA and coding guidelines.

Per task folder (`doc/backlog/TASK-NNN-name/`):

| File | Role |
|------|------|
| `task.md` | **Input + size update** — read scope, dependencies, settled notes; update `size` (and `updated`) in frontmatter only |
| `requirements.md` | **Output** — fill or refine **this** file |
| `design.md`, `plan.md`, `review.md` | Do not edit unless explicitly asked (if `design.md` is already filled, align FRs and flag conflicts) |

Broader context (read selectively):

- **`doc/specs/*.md`:** read existing capability specs touched by the task to anchor `## Behavioral delta` (`ADDED` / `MODIFIED` / `REMOVED`) and prevent contradicting live guarantees.
- **Epic membership:** if `task.md` has `epic: EPIC-NNN`, resolve active `doc/backlog/EPIC-NNN-*/` (`epic.md` incl. `## Delivery profile` & `## Behavioral delta`, plus master-design sections in `task.md` `## Master design`). Do **not** browse `doc/backlog/archive/` (follow only a concrete live link if the epic was archived; prefer `doc/specs/` and `doc/design/`). Stay strictly inside `## Scope boundary`.
- **Delivery profile (epic members):** read `epic.md` `## Delivery profile` (`integration_boundary`, `internal_compat`, `external_contract`) and keep the two compatibility horizons separate:
  - **`internal_compat`** — state *between* member tasks. If `none`, do NOT add FRs/criteria for intermediate cross-task deploy states.
  - **`external_contract`** — obligation to already-deployed/persisted state at epic merge. ALWAYS in force: keep upgrade/migration safety for real Redis/ChromaDB data on first boot after merge.
- `doc/design/` and `doc/design/decisions/ADR-*.md` — when cross-cutting protocols, privacy (`ADR-000`), isolation (`ADR-001`), or grounded delivery (`ADR-004`) apply.
- Dependency tasks linked via `[[TASK-NNN]]` in `task.md`.

## Workflow

```
- [ ] Task folder resolved; task.md read (requirements.md initialized if missing)
- [ ] Relevant doc/specs/*.md, project docs & targeted code reviewed
- [ ] Blocking / observable questions (incl. epic Behavioral delta gaps) asked; internal assumptions labeled
- [ ] Preliminary size estimated (XS | S | M | L | XL)
- [ ] Two-horizon requirements.md filled (Behavioral delta + Task requirements; + System impact if size = XS)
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

### 4. Fill two-horizon `requirements.md`

- **Context** — concise problem, stakeholders, and delivery horizon note (if epic member).
- **Upper horizon — `## Behavioral delta` (by `integration_boundary`; see [`doc/AGENTS.md`](../../../doc/AGENTS.md#ownership-of-behavioral-delta-by-integration_boundary)):**
  - **Standalone task or vertical-slice epic member (`integration_boundary: task | checkpoint`):**
    - Boundary matches `observable: yes` in `run-task`. If the task is a pure refactoring, test harness, or internal slice with zero external user/operator behavioral change, write `None (internal slice).`
    - Otherwise write one or more guarantee blocks targeting `doc/specs/<capability>.md`:
      ```markdown
      ### <Guarantee title>
      - **Spec:** `doc/specs/<capability>.md`
      - **Operation:** `ADDED` | `MODIFIED` | `REMOVED`

      The system MUST ...

      #### Scenario: <Scenario name>
      - **WHEN** ...
      - **THEN** ...
      ```
      *(Optional `- **GIVEN** ...` before `WHEN`. For `MODIFIED`, write the complete resulting guarantee block as it should stand in `doc/specs/<capability>.md` after merge. **No User Stories** and **strictly zero Python class, method, DTO, or IODA layer names** in `## Behavioral delta`.)*
  - **Horizontal epic member (`integration_boundary: epic`):**
    - Do **not** duplicate the delta; write:
      `Owned by EPIC-NNN — see [[backlog/EPIC-NNN-slug/epic#Behavioral delta|epic.md#Behavioral delta]].`
    - **Unaccounted external effect check:** if this task introduces or alters an external user/operator behavior not yet covered in `epic.md#Behavioral delta` (e.g. a privacy or config follow-up like `TASK-013`), **stop and propose a concrete patch to `epic.md#Behavioral delta`** (confirm with the user before editing `epic.md`; in `run-task` cold mode put the proposed patch in `questions.blocking`).
- **Lower horizon — `## Task requirements` (`### FR-1…`):** sequential `### FR-N: …` headings; imperative statement + `- [ ]` **testable**, pass/fail acceptance criteria naming concrete engineering/observable outcomes (Python class, DTO, fake, and IODA layer names are legal here). Every guarantee/scenario in `## Behavioral delta` (or in `epic.md#Behavioral delta` realized by this task) must map to at least one `FR-N`.
- **Constraints & assumptions** — technical/IODA/ADR constraints and explicit labeled assumptions.
- **Out of scope** — explicit exclusions (deferred to sibling/follow-up tasks).
- **`## System impact` (`XS` fast-track ONLY):** when `size: XS`, append a concrete inventory table (including any live `doc/design/<subsystem>.md` protocol doc that must be updated, plus `Protocol docs (doc/design/*): none affected.` when none apply; `doc/specs/*` is synced by `close-task` from `Behavioral delta`) so `implement-task` and `review-task` have an exact file/IODA contract without `design.md`:
  ```markdown
  ## System impact

  | Path / class | IODA | Op | Change | FR |
  |--------------|------|----|--------|----|
  | `yoda/...` | Core / Provider / ... | edit | concise change | FR-1 |

  Protocol docs (`doc/design/*`): none affected.
  ```

Update frontmatter (`id`, `doc: requirements`, `updated: YYYY-MM-DD`) and keep the template back-link line (`← [[backlog/TASK-NNN-…/task|Back to task]]`). Update `size` and `updated` in `task.md` frontmatter (leave `task.md` body untouched unless asked).

## Do not

- Edit `design.md`, `plan.md`, `review.md`, or `epic.md` without explicit user confirmation
- Browse `doc/backlog/archive/`
- Duplicate long prose from `task.md`
- Write User Stories or leak Python class, method, DTO, or IODA layer names into `## Behavioral delta`
- Invent untestable criteria or defensive criteria excluded by `internal_compat: none` (while never dropping `external_contract` upgrade safety)
- Leave template placeholders (`Criterion 1`, `Requirement name`, `<Guarantee title>`, `<capability>`) in `requirements.md`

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
