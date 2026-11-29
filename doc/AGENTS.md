# AGENTS.md

`doc/` is the documentation root and Obsidian vault. Code conventions (IODA, coding
guidelines, tests): [../AGENTS.md](../AGENTS.md).

## Layout

```
doc/                      ← vault root, read from here
├── AGENTS.md             ← this file
├── specs/                ← live external behavioral contracts (<capability>.md; current state only)
├── backlog/              ← project tasks
│  ├── main.md            ← operational notes and project backlog
│  ├── archive/           ← frozen historical epics and tasks
│  │  ├── EPIC-NNN-name/  ← closed epic record (not a source of truth)
│  │  └── TASK-NNN-name/  ← archived tasks
│  ├── EPIC-NNN-name/     ← active epic: connected set of tasks
│  │  ├── epic.md         ← goal, decomposition map, Behavioral delta, shared branch, live rollup
│  │  └── design.md       ← master design (cross-cutting; SoT for member tasks)
│  └── TASK-NNN-name/     ← active task folder (flat; an epic member carries `epic: EPIC-NNN`)
│     ├── task.md         ← task definition, status, context, and relationships
│     ├── requirements.md ← Behavioral delta (or epic pointer) + FR-N task requirements
│     ├── design.md       ← how it works, solutions, diagrams
│     ├── plan.md         ← step-by-step implementation plan
│     ├── review.md       ← review findings + verdict
│     └── implementation-notes.md ← (optional) incidents, workarounds, ADR candidates from execution
├── design/               ← cross-cutting multi-component protocol documents
│  └── decisions/         ← immutable architecture decision records (ADRs)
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
| `specs/<capability>.md` | Live external behavioral contract (`Guarantee` + `WHEN`/`THEN` scenarios; current state only, zero delta history) |
| `task.md` | Entry point: scope, status, `size`, dependencies, settled decisions |
| `requirements.md` | Two-horizon spec: `Behavioral delta` (or epic pointer) + `Task requirements` (`FR-N` + AC; + `System impact` on `XS`) |
| `design.md` | Architecture, interfaces, decisions, `System impact` inventory (incl. `doc/design/*` sync), `plan_needed` flag |
| `plan.md` | Slim execution checklist (`M`/`L` and complex `S`): stages, steps, `last_step`, FR coverage |
| `review.md` | Contract-compliance gate: `verdict`, FR & `Behavioral delta` alignment, `doc/design/*` sync, findings, follow-ups |
| `implementation-notes.md` | Optional execution log: incidents, workarounds, ADR candidates |
| `EPIC-NNN/epic.md` | Epic goal, decomposition, delivery profile, `Behavioral delta` (when `integration_boundary: epic`), live rollup |
| `EPIC-NNN/design.md` | Epic master design — cross-cutting architecture (active epics) |
| `backlog/archive/` | Frozen historical backlog; link-only access; never SoT |
| `design/` | Cross-cutting multi-component protocol documents |
| `design/decisions/` | Immutable ADRs (architectural invariants and prohibitions) |
| `runbooks/` | Operational procedures |

## Behavioral specs & archival lifecycle

### What survives `backlog/archive/`

When a task or epic moves to `backlog/archive/`, three durable destinations hold everything that still governs the live system:

1. **External behavioral contract → `doc/specs/<capability>.md`.** Continuously maintained aggregate per capability domain. Contains **only the current live behavior** of the system — never task IDs, changelogs, or git-like delta history.
2. **Architectural invariants & prohibitions → `doc/design/decisions/ADR-NNN-*.md`.** Immutable decision records (`Context`, `Decision`, `Rejected options`, `Consequences`).
3. **Cross-cutting multi-component protocols → `doc/design/<subsystem>.md`.** Reserved strictly for complex multi-component protocols (e.g. `agent-two-phase-protocol.md`, `agent-grounded-outcomes.md`). Local method signatures, DTO field tables, and file inventories stay in archived task folders.

### Notation (`doc/specs/<capability>.md` and `Behavioral delta`)

- **No User Stories** («As a user, I want…»).
- **Strictly zero Python class names, method names, DTOs, or internal IODA layer names** (`Core`, `Provider`, `Portal`, `Integration`, `API`, etc. are forbidden in `doc/specs/` and `Behavioral delta`). External operator surfaces (`settings.json` keys, CLI flags, persisted data lifecycle) are allowed where they form part of the external contract.
- **Structure of `doc/specs/<capability>.md`:** concise `## Purpose`, then `## Guarantees` containing named `### <Guarantee title>` sections with normative `MUST` / `MUST NOT` statements and verifiable black-box scenarios `#### Scenario: <name>` using `- **WHEN** …` / `- **THEN** …` (and optional `- **GIVEN** …`), suitable as a basis for black-box / e2e tests.

### Ownership of `Behavioral delta` (by `integration_boundary`)

- **Standalone tasks & vertical-slice epic members (`integration_boundary: task | checkpoint`):** `TASK-NNN/requirements.md` has two horizons:
  1. `## Behavioral delta` — either `None (internal slice).` (for pure refactorings and internal work) or `ADDED` / `MODIFIED` / `REMOVED` guarantee blocks targeting `doc/specs/<capability>.md` (the boundary matches `observable: yes` in `run-task`). Merged into `doc/specs/` by `close-task` when the task closes.
  2. `## Task requirements` (`### FR-1…`) — engineering requirements and `- [ ]` acceptance criteria for the slice (where Python classes, DTOs, test fakes, and IODA layers are legal).
- **Horizontal / layered epics (`integration_boundary: epic`, `decomposition_principle: functional`):**
  - `EPIC-NNN/epic.md` owns `## Behavioral delta`, where each guarantee block declares `- **Spec:** doc/specs/<capability>.md`, `- **Operation:** ADDED | MODIFIED | REMOVED`, `- **realized_by:** TASK-NNN`, and `- **synced:** yes | no` (enabling early sync on Milestone merges without re-merging at epic close).
  - Member `TASK-NNN/requirements.md` does **not** duplicate the delta: `## Behavioral delta` states `Owned by EPIC-NNN — see [[backlog/EPIC-NNN-slug/epic#Behavioral delta|epic.md#Behavioral delta]].`, followed immediately by `## Task requirements` (`FR-N`).
  - If a member task uncovers a new unaccounted external behavioral effect, `create-requirements` or `close-task` proposes a patch to `epic.md#Behavioral delta`. `close-task` merges `synced: no` blocks whose `realized_by` tasks are `done` into `doc/specs/` at Milestone or epic close-out and flips `synced: yes`.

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
  After an epic or task is archived, external behavioral contracts live in
  `doc/specs/`, invariants in `doc/design/decisions/` (ADRs), and complex
  cross-cutting protocols in `doc/design/`; the archive is historical only.
- Project ADRs live under `design/decisions/`.
