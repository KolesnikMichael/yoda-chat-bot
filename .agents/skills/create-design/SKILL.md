---
name: create-design
description: Drafts and fills doc/backlog task design.md from task.md and requirements.md after requirements review, sets the canonical System impact inventory and plan_needed flag, and routes S tasks with plan_needed=no directly to implement-task. Use when the user asks to create or complete design, architecture decisions, API/data model sections, or diagrams for a backlog task; provides a design path, task folder, or task id (TASK-NNN). Part of the adaptive flow task → requirements → design → [plan →] implementation → review → close.
---

# Create Design

Produce a complete `design.md` for a backlog task after reviewing `requirements.md`, project architecture, and targeted code. Establish IODA-compliant boundaries, concrete interfaces, the canonical `System impact` file inventory, and whether a separate `plan.md` is needed (`plan_needed: yes | no`).

## Input (resolve first)

The user may pass **one** of:

| Input | Resolution |
|-------|------------|
| Path to `design.md` | Task folder = parent directory |
| Path to task folder (e.g. `doc/backlog/TASK-007-skill-selection/`) | `design.md`, `requirements.md`, and `task.md` inside that folder |
| Task id (`TASK-007`, `007`, `7`) | Find folder: `doc/backlog/TASK-{NNN}-*/` (zero-pad to 3 digits) |

If multiple folders match or none exist, stop and ask. Never look in `doc/backlog/archive/` to resolve active tasks.

```bash
ls -d doc/backlog/TASK-{NNN}-*
```

## Prerequisites

1. **`task.md`** exists and is readable.
2. **`requirements.md`** exists and is substantially filled (FR-N with testable acceptance criteria, no `Criterion 1` placeholders). If missing or a stub, **stop** and advise running **create-requirements**.
3. If `design.md` is missing in the resolved task folder — or is still an unfilled legacy stub (`<yoda/...>`) — initialize/refresh it from the `design` stub in [`doc/templates/new-task.md`](../../../doc/templates/new-task.md) before filling — do not stop to ask for the template.
4. **Legacy pre-spec `requirements.md` backfill:** if `requirements.md` was already filled under the older layout (no `## Behavioral delta` section), backfill `## Behavioral delta` cleanly: for `integration_boundary: epic` members, insert `Owned by EPIC-NNN — see [[backlog/EPIC-NNN-slug/epic#Behavioral delta|epic.md#Behavioral delta]].` mechanically; for standalone / `task` / `checkpoint` tasks, insert `None (internal slice).` when `observable: no`, or propose the observable `Behavioral delta` patch via user confirmation (`questions.blocking` in cold mode).

## Documentation map

Read [doc/AGENTS.md](../../../doc/AGENTS.md) for vault layout; root [AGENTS.md](../../../AGENTS.md) for the **IODA architecture** (Integration / Core / Provider / Portal / Data / API), naming conventions, and hard dependency rules; [coding_behavior.md](../../../coding_behavior.md) for simplicity bias.

Per task folder (`doc/backlog/TASK-NNN-name/`):

| File | Role |
|------|------|
| `task.md` | **Input + size update** — read scope, dependencies, settled notes; update `size` (and `updated`) in frontmatter |
| `requirements.md` | **Input** — FRs and acceptance criteria. Do not edit unless the user confirms a proposed FR patch |
| `design.md` | **Output** — fill or refine **this** file |
| `plan.md`, `review.md` | Do not edit unless explicitly asked |

Broader context (read selectively):

- **`doc/specs/*.md`:** read any capability spec referenced in `requirements.md#Behavioral delta` (or `epic.md#Behavioral delta` for `integration_boundary: epic` tasks) to verify external guarantee alignment.
- **Epic membership:** if `task.md` has `epic: EPIC-NNN`, read `doc/backlog/EPIC-NNN-*/epic.md` (incl. `## Delivery profile` & `## Behavioral delta`) + the master-design sections in `task.md` `## Master design`, and **reference** them (`[[<master-design>#Section]]`) instead of restating cross-task architecture. Flag any new cross-task decision for the master design.
- **Delivery profile (epic members):** read `epic.md` `## Delivery profile` and keep the two horizons separate:
  - **`internal_compat`** — if `none`, do NOT design shims or optional defaults for intermediate cross-task deploy states.
  - **`external_contract`** — ALWAYS in force at merge: keep migration/upgrade design that meets real Redis/ChromaDB data on first boot after merge.
- `doc/design/`, `doc/design/decisions/ADR-*.md`, and linked dependency `design.md` files — check whether any live cross-cutting protocol doc in `doc/design/*.md` is affected by this change.

## Workflow

```
- [ ] Task folder resolved; task.md and requirements.md read
- [ ] Relevant project docs, dependency designs, and targeted code reviewed
- [ ] Requirements review checklist completed (incl. IODA compliance)
- [ ] Blocking / observable questions resolved; internal decisions recorded
- [ ] design.md filled (incl. canonical System impact with Op column)
- [ ] Size refined + plan_needed (yes | no) set in design.md frontmatter
```

### 1. Read task, requirements, docs, and targeted code

- Map every **FR-N** to a design hook without pasting FR prose (`[[requirements|FR-2]]` or `FR-2`). Respect **Out of scope** and settled decisions in `task.md`.
- Inspect only the `yoda/` and `tests/` modules touched by the task to confirm real class/method names, constructor call sites, and test fakes (`tests/fakes.py`).

### 2. Review requirements ([requirements-review.md](requirements-review.md))

Run dimensions 1–8 before finalizing architecture:

- **Gap** → stop; propose concise FR patch; apply to `requirements.md` only after user confirmation.
- **Conflict** → stop; resolve with the user; record in **Decisions made**.
- **Pass** → proceed (in interactive mode, show a compact summary table; in `run-task` cold mode, omit chat prose).

### 3. Resolve open items

- **Stop and ask** (via `AskQuestion` in interactive sessions when discrete options exist) when requirements are contradictory/untestable, multiple architectures differ materially in cost/risk, or an **observable** user/operator surface (Telegram UX/copy, persisted Redis/Chroma data, `settings.json`, CLI/runbook contract) has multiple valid options.
- Internal engineering choices (`observable: no`: IODA helper split, private names, test layout, internal ordering with identical postconditions) should be decided directly using simplicity + IODA rules and recorded in **Key decisions** or **Decisions made**.

### 4. Fill `design.md`

- **Solution overview** — one dense paragraph: approach + rationale (do not restate `requirements.md` Context or Out of scope).
- **Architecture** — include a `mermaid` diagram **only** when ≥2 components interact in a non-obvious way; for localized 1–3 file edits, a short component/IODA table or 2-line note is cleaner than boilerplate boxes. Always state IODA categories and respect `*Core` / `*Provider` / `*Portal` naming.
- **Key decisions** — one `### Decision N:` per non-obvious choice (`Context` / `Options` / `Choice` / `FR`; flag **ADR candidates**).
- **Interfaces** — concrete method signatures, DTO fields, protocol contracts, and exact required user-visible strings. **Keep concise:** do not write full test bodies or step-by-step prose pseudocode of trivial glue; lock edge cases via FR criteria and 1-line contract invariants.
- **System impact** — **canonical artifact inventory** consumed directly by `create-plan`, `implement-task`, and `review-task`:
  `| Path / class | IODA | Op | Change | FR |`
  where `Op` is `create | edit | delete | rename`. List every production, wiring, skill spec, runbook, live `doc/design/<subsystem>.md` protocol doc, and test file to touch — no vague aggregates like «mind changes». Verify IODA hard rules (Operations never depend on other Operations/Integrations).
  - **Protocol-doc sync declaration:** explicitly state whether this task alters an existing cross-cutting protocol in `doc/design/*.md` (e.g. `agent-two-phase-protocol.md`, `agent-grounded-outcomes.md`, `agent-skill-selection.md`, `agent-execution-constraints.md`, `agent-timezone-scheduling.md`, `prompts/summarizer.md`). If **yes**, include a concrete `doc/design/<subsystem>.md` (`Op: edit`) row in the table; if **no**, write `Protocol docs (doc/design/*): none affected.` immediately below the table. *(Do not list `doc/specs/*` in `System impact` unless the task itself is a standalone docs task — `close-task` merges `Behavioral delta` into `doc/specs/` after review.)*
- **Decisions made (from requirements review)** — include table if review resolved items; omit if none.
- **Open questions** — `None.` (or strictly non-blocking items with owner and affected FRs).

Verify dimension 9 (**Execution / plan readiness**) in [requirements-review.md](requirements-review.md) before saving.

### 5. Refine `size` and set `plan_needed`

Update `size` in `task.md` frontmatter and `plan_needed: yes | no` in `design.md` frontmatter:

| Size | Criteria | `plan_needed` | Next skill |
|------|----------|---------------|------------|
| `XS` | 1–2 prod files, ≤2 FRs, no state migration | `no` | **`implement-task`** |
| `S` (linear) | ≤6 files, ≤4 FRs, single slice / obvious edit order in `System impact`, no multi-stage migration or wide constructor churn | `no` | **`implement-task`** (skip `create-plan`) |
| `S` (complex) | Multi-stage ordering hazard, wide call-site churn, or persistent-state / `settings.json` migration | `yes` | **`create-plan`** |
| `M` | Multiple IODA layers (`Data + Core + Provider/Portal + Integration`), 5–10 FRs | `yes` | **`create-plan`** |
| `L` | >10 FRs, non-trivial migration, or cross-subsystem change | `yes` | **`create-plan`** |
| `XL` | >15 FRs or clearly multi-deliverable | `n/a` | **`create-epic`** (use `design.md` as master-design seed) |

```yaml
---
id: TASK-NNN
doc: design
updated: YYYY-MM-DD
plan_needed: yes | no
---
```

Keep the template back-link line (`← [[backlog/TASK-NNN-…/task|Back to task]] | [[…/requirements|Requirements]]`).

## Do not

- Edit `requirements.md` without user confirmation, or edit `plan.md` / `review.md` unless asked
- Browse `doc/backlog/archive/`
- Duplicate FR prose or write multi-screen test implementations inside `design.md`
- Design shims for states excluded by `internal_compat: none`, or drop `external_contract` upgrade safety
- Leave placeholders (`Option A`, `Component A`, `<yoda/...>`) or vague `System impact` rows
- Place any class in violation of IODA hard rules

## Output

**Cold mode (`run-task`):** when invoked by the `run-task` cold prompt, omit the chat review table and conversational summary; return **only** the structured block requested by that prompt (include `plan_needed: yes|no` in `gate`).

**Interactive mode:** briefly report:

1. Task id, path to `design.md`, `size`, and `plan_needed` (`yes` | `no`)
2. Compact requirements-review status (1–9) + any proposed `requirements.md` patch
3. Key decisions (one-liners; flag ADR candidates) and any assumptions/deferred items
4. Next skill: **`implement-task`** (`plan_needed: no`), **`create-plan`** (`plan_needed: yes`), or **`create-epic`** (`XL`)
