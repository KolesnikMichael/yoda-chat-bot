---
name: explore-task
description: >-
  Explores an idea, bug, or rough backlog note against the codebase and IODA
  architecture before committing to the task pipeline — compares approaches,
  settles observable user/operator decisions in conversation, estimates task
  size, and on request scaffolds a pipeline-ready TASK-NNN folder (or updates
  an existing task.md) so run-task can execute without stops. Use when the user
  wants to think through, investigate, spike, shape, or scope a change before
  writing formal specs, or invokes explore-task.
---

# Explore Task

No-stakes thinking partner upstream of `run-task` / `create-requirements` / `create-epic`. Investigate the codebase, weigh IODA-compliant options, settle observable decisions while they are still cheap words, and crystallize into `task.md` only when asked.

## Input

The user may provide **any** of:

- A free-form idea, bug symptom, or architectural question
- A note or bullet from `doc/backlog/main.md`
- An existing `TASK-NNN` id or path to `doc/backlog/TASK-NNN-*/task.md` to sharpen before running the pipeline

## Documentation map

Read [AGENTS.md](../../../AGENTS.md) for IODA, [coding_behavior.md](../../../coding_behavior.md) for simplicity-first bias, and [doc/AGENTS.md](../../../doc/AGENTS.md) for vault rules and `doc/specs/` behavioral contract notation.

- Read selectively: `doc/specs/*.md` (current external behavioral guarantees), `doc/design/*`, `doc/design/decisions/ADR-*.md`, active `doc/backlog/EPIC-NNN-*/` if relevant, and targeted `yoda/` + `tests/` files.
- **Archive rule:** never browse or search `doc/backlog/archive/` to gather context; only follow a concrete link from a live document.

## Workflow

```
- [ ] Problem / question framed
- [ ] As-built baseline inspected in yoda/, tests/, doc/specs/, and doc/design/
- [ ] 2–3 IODA-compliant options compared with one recommendation + size estimate
- [ ] Observable user/operator choices surfaced and settled in conversation
- [ ] (Only on user confirmation) TASK-NNN folder scaffolded or task.md updated
```

### 1. Inspect the as-built baseline (read-only)

Trace the relevant code path end-to-end (Integration → Core / Provider / Portal → API façade) and check matching `doc/specs/<capability>.md` guarantees so options rest on facts, not guesses:

- Current external contract in `doc/specs/*.md`, internal protocols in `doc/design/*`, existing DTOs/contracts, and test seams (`tests/fakes.py`)
- Applicable invariants (`ADR-000` sensitive data/logging, `ADR-001` user isolation, `ADR-004` grounded capability-agnostic delivery, IODA hard dependency rules)

**Default state is strictly read-only:** do not edit `yoda/`, `tests/`, or `doc/` during exploration.

### 2. Weigh options and recommend the simplest one

Present **2–3 viable approaches** concisely (or 1 if only one IODA-clean design exists):

- How each fits IODA (`Integration` vs `*Core` vs `*Provider` / `*Portal` / `API`)
- Trade-offs (blast radius, persistent-state impact, compatibility)
- Preliminary size (`XS` | `S` | `M` | `L` | `XL`) and expected pipeline track (`XS` fast-track, `S` direct, `M/L` full, `XL` → epic)
- **One explicit recommendation** biased toward simplicity (`coding_behavior.md`: minimum code, no speculative abstractions)

### 3. Settle observable forks upfront

Anything `run-task` would later treat as `observable: yes` is cheapest to resolve right now. Proactively ask (via `AskQuestion` when discrete options exist, otherwise in chat) about any ambiguity in:

- **Telegram UX & claims:** user-visible behavior, reply/warning semantics, confirmation steps, privacy/erasure guarantees
- **Persisted state (`external_contract`):** what is read, migrated, kept, or deleted in Redis or ChromaDB
- **Operator contract:** `settings.json` keys/defaults, CLI flags/exit behavior, runbook prerequisites, admin notices

Skip internal micro-questions (private names, helper placement, test fixture layout) unless they create a real architectural trade-off.

### 4. Crystallize on request (scaffold or update)

Write files **only** when the user asks to capture the result (e.g. «создай задачу», «оформи TASK», «обнови task.md», or says yes when you offer to scope it):

- **If estimated `XL`:** advise creating an epic instead; if asked, draft the `Goal / Outcomes` and master-design outline for [`new-epic.md`](../../../doc/templates/new-epic.md) so the user can run **create-epic**.
- **If updating an existing `TASK-NNN`:** update `task.md` (`Description`, `Context (as-built baseline)`, `Scope boundary`, settled observable choices in `Notes`, preliminary `size` in frontmatter, `updated: <today>`). Ensure sibling stubs (`requirements.md`, `design.md`, `plan.md`, `review.md`) exist per [`new-task.md`](../../../doc/templates/new-task.md).
- **If creating a new standalone or epic-member task:**
  1. Scan directory names across both active and archived backlog to pick the next free zero-padded `TASK-NNN` id without opening archived files:
     ```bash
     ls -1d doc/backlog/TASK-* doc/backlog/archive/TASK-* 2>/dev/null
     ```
  2. Create `doc/backlog/TASK-NNN-<hyphenated-slug>/` with `task.md` + the four sibling stubs (`requirements.md`, `design.md`, `plan.md`, `review.md`) matching [`new-task.md`](../../../doc/templates/new-task.md).
  3. Set preliminary `size` in `task.md` frontmatter and fill `task.md` thoroughly enough that downstream cold agents do not need to re-ask settled questions:
     - **Description** — clear problem and target outcome
     - **Context (as-built baseline)** — concise factual summary of current code paths
     - **Scope boundary** — explicit **In scope** and **Out of scope** bullets
     - **Notes** — every observable decision agreed during exploration (verbatim constraints, settings paths, edge-case choices, and which `doc/specs/<capability>.md` guarantees will be `ADDED`/`MODIFIED`/`REMOVED` or whether the task is `None (internal slice).`)

## Do not

- Write production/test code or create `doc/backlog/` files before the user asks or confirms
- Browse or read files inside `doc/backlog/archive/` (directory-name listing for free-ID scan is the sole exception)
- Propose designs that violate IODA (e.g. `Provider` calling `Provider`, business logic in `Integration`)
- Dump formal FR checkboxes or step-by-step plans into chat during open exploration — keep conversation fluid until scoping

## Output (after crystallizing)

1. Path to created/updated `task.md` and preliminary `size` (+ expected pipeline track)
2. Settled observable decisions recorded in `task.md`
3. Next step: **`run-task TASK-NNN`** (turnkey) or **`create-requirements TASK-NNN`** (step-by-step)
