# AGENTS.md

`doc/` is the documentation root and Obsidian vault. Code conventions (IODA, coding
guidelines, tests): [../AGENTS.md](../AGENTS.md).

## Layout

```
doc/                      ← vault root, read from here
├── AGENTS.md             ← this file
├── backlog/              ← project tasks
│  ├── main.md            ← operational notes and project backlog
│  ├── archive/           ← frozen historical epics and tasks
│  │  ├── EPIC-NNN-name/  ← closed epic record (not a source of truth)
│  │  └── TASK-NNN-name/  ← archived tasks
│  ├── EPIC-NNN-name/     ← active epic: connected set of tasks
│  │  ├── epic.md         ← goal, decomposition map, shared branch, live rollup
│  │  └── design.md       ← master design (cross-cutting; SoT for member tasks)
│  └── TASK-NNN-name/     ← active task folder (flat; an epic member carries `epic: EPIC-NNN`)
│     ├── task.md         ← task definition, status, context, and relationships
│     ├── requirements.md ← what needs to be done and acceptance criteria
│     ├── design.md       ← how it works, solutions, diagrams
│     ├── plan.md         ← step-by-step implementation plan
│     ├── review.md       ← review findings + verdict
│     └── implementation-notes.md ← (optional) incidents, workarounds, ADR candidates from execution
├── design/               ← project-level architectural documents
│  └── decisions/         ← architecture decision records (ADRs)
├── runbooks/             ← operational procedures
├── templates/            ← Templater templates (ignore as content)
├── .obsidian/            ← vault files (ignore as content)
└── misc/                 ← other documents (ignore as content)
```

Tasks are **flat** under `backlog/` even when they belong to an epic; membership is
the `epic:` attribute in `task.md`, not folder nesting. Branch strategy for epic
members is defined in the epic's `epic.md` (`## Delivery profile`); see **create-epic**
and **implement-task** skills.

### `backlog/archive/`

Frozen historical backlog: closed epic and task folders. Not a source of truth for
current behavior. When archiving an epic, move the epic and every member task together.

**Agents must:**

- **Not browse or search** `backlog/archive/` to find context.
- **Not edit** anything under `backlog/archive/` unless the user explicitly
  asks to change the archive.
- **Only open** an archived file when following a **concrete link** from a
  non-archived document (e.g. `doc/design/*`, an active task, or a module
  `AGENTS.md`). After reading the linked section, do not explore sibling
  archive files.

See also [backlog/archive/AGENTS.md](backlog/archive/AGENTS.md).

## Artifact roles

Always start with `task.md` — it links to the rest.

| Artifact | Role |
| -------- | ---- |
| `task.md` | Entry point: scope, status, `size`, dependencies, settled decisions |
| `requirements.md` | FR-N functional requirements and acceptance criteria (+ `System impact` on `XS` fast-track) |
| `design.md` | Architecture, interfaces, decisions, `System impact` inventory, `plan_needed` flag |
| `plan.md` | Slim execution checklist (`M`/`L` and complex `S`): stages, steps, `last_step`, FR coverage |
| `review.md` | Plan/contract-compliance gate: `verdict`, findings, follow-ups |
| `implementation-notes.md` | Optional execution log: incidents, workarounds, ADR candidates |
| `EPIC-NNN/epic.md` | Epic goal, decomposition, delivery profile, live rollup |
| `EPIC-NNN/design.md` | Epic master design — cross-cutting architecture (active epics) |
| `backlog/archive/` | Frozen historical backlog; link-only access; never SoT |
| `design/` | Project-level architecture |
| `design/decisions/` | ADRs |
| `runbooks/` | Operational procedures |

## Pipeline (agents)

Backlog work runs through skills in `.agents/skills/`. **Do not re-derive workflow
from this file** — suggest the user to invoke the matching skill.

| Phase | Skill |
| ----- | ----- |
| Explore / shape idea | `explore-task` |
| Decompose epic | `create-epic` |
| Full per-task pipeline | `run-task` |
| Requirements | `create-requirements` |
| Design | `create-design` |
| Plan | `create-plan` |
| Implement | `implement-task` |
| Review | `review-task` |
| Close | `close-task` |

### Adaptive tracks (by `size` and `plan_needed`)

- **Explore first (optional):** `explore-task` investigates code, settles observable trade-offs in chat, and can scaffold a `TASK-NNN` folder.
- **`XS` fast-track:** `create-requirements` (includes `## System impact`) → `implement-task` → `review-task` → `close-task`.
- **`S` direct track (`plan_needed: no` in `design.md`):** `create-requirements` → `create-design` → `implement-task` → `review-task` → `close-task`.
- **Full track (`M`, `L`, or `S` with `plan_needed: yes`):** `create-requirements` → `create-design` → `create-plan` → `implement-task` → `review-task` → `close-task`.
- **Epic (`XL` or multi-task initiative):** `create-epic` first, then the per-task flow for each member.
- `run-task` dispatches the appropriate track automatically, one fresh agent per phase, offering a 3-bucket model selector upfront (`Specs & Design`, `Plan, Code & Close`, `Independent Review`). Naming a single phase skill always runs that phase.

## Templates & frontmatter

Authoritative stubs and frontmatter: `templates/new-task.md`, `templates/new-epic.md`,
`templates/new-adr.md`. Create new tasks/epics from these templates in Obsidian or via
`explore-task` / `create-epic` — do not hand-roll ad-hoc layouts. If an existing task
folder is missing a sibling stub (`requirements.md`, `design.md`, `plan.md`, `review.md`),
pipeline skills initialize it from `templates/new-task.md`. ID scans check folder/file
names under `backlog/` (including `archive/` names only, never opening archived content)
or `design/decisions/`; colliding IDs are rejected.

## Vault invariants

- Do not change the `backlog/` folder layout without explicit instruction.
- Do not browse or edit `backlog/archive/` except as allowed under
  [`backlog/archive/`](#backlogarchive) (link-following only; no edits unless
  the user explicitly requests an archive change).
- Cross-cutting epic architecture belongs in the **active** epic master design;
  member `design.md` files **reference** it, they do not restate decisions.
  After an epic is archived, durable contracts live in `doc/design/` (and ADRs);
  the archive is historical only.
- Project ADRs live under `design/decisions/`.
