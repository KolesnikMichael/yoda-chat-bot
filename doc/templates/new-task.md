<%*
// Next free TASK-NNN across active backlog/ and backlog/archive/ (folder names only).
const _idScan = (prefix, roots) => {
  const re = new RegExp("^" + prefix + "-(\\d+)");
  const used = new Set();
  let max = -1;
  const visit = (folder) => {
    if (!folder || !folder.children) return;
    for (const child of folder.children) {
      const m = child.name.match(re);
      if (m) {
        const n = parseInt(m[1], 10);
        used.add(n);
        if (n > max) max = n;
      }
      if (child.children) visit(child);
    }
  };
  for (const root of roots) visit(app.vault.getAbstractFileByPath(root));
  return { max, used };
};

const _taskIds = _idScan("TASK", ["backlog"]);
const suggested = String(_taskIds.max + 1);
const num  = await tp.system.prompt("Task number (next free: " + suggested + ")", suggested);
const name = await tp.system.prompt("Hyphenated name (e.g. skill-selection)");

if (!num || !name) { new Notice("Task creation cancelled."); return; }
if (!/^\d+$/.test(num.trim())) {
  new Notice("Task number must be digits only."); return;
}
const numInt = parseInt(num.trim(), 10);
if (_taskIds.used.has(numInt)) {
  new Notice("TASK-" + String(numInt).padStart(3, "0") + " already exists (active or archive).");
  return;
}

const rawEpic = (await tp.system.prompt("Epic ID/folder (e.g. EPIC-001) or blank for standalone") || "").trim().replace(/^backlog\//, "").replace(/\/$/, "");
let epicDir = "";
let epic = "";
if (rawEpic) {
  const m = rawEpic.match(/^EPIC-(\d+)/i);
  if (!m) { new Notice("Invalid epic identifier: " + rawEpic); return; }
  epic = "EPIC-" + String(parseInt(m[1], 10)).padStart(3, "0");
  const backlogRoot = app.vault.getAbstractFileByPath("backlog");
  const found = backlogRoot && backlogRoot.children
    ? backlogRoot.children.find(c => c.children && (c.name === rawEpic || c.name.startsWith(epic + "-")))
    : null;
  epicDir = found ? found.name : rawEpic;
}
const inEpic     = epic.length > 0;
const epicBranch = inEpic ? "feat/" + epicDir : "";
let epicOwnsDelta = inEpic;
let epicStrategy  = "epic-branch";
if (inEpic) {
  const epicFile = app.vault.getAbstractFileByPath("backlog/" + epicDir + "/epic.md");
  if (epicFile && !epicFile.children) {
    const epicText = await app.vault.cachedRead(epicFile);
    const bm = epicText.match(/\*\*integration_boundary:\*\*\s*`?(task|checkpoint|epic)`?/);
    if (bm && bm[1] !== "epic") epicOwnsDelta = false;
    const sm = epicText.match(/\*\*integration_strategy:\*\*\s*`?(epic-branch|trunk-based|sequential-branches)`?/);
    if (sm) epicStrategy = sm[1];
  }
}

const slug   = name.trim().replace(/\s+/g, "-");
const id     = "TASK-" + String(numInt).padStart(3, "0");
const folder = "backlog/" + id + "-" + slug;
const title  = slug.replace(/-/g, " ");
const today  = tp.date.now("YYYY-MM-DD");

await tp.file.move(folder + "/task");

const requirements = [
  "---",
  "id: " + id,
  "doc: requirements",
  "updated: " + today,
  "---",
  "",
  "# " + id + ": " + title + " — Requirements",
  "",
  "← [[" + folder + "/task|Back to task]]",
  "",
  "## Context",
  "",
  "Why this task is needed. What problem it solves, for whom, under what conditions.",
  "",
  "## Behavioral delta",
  "",
  ...(epicOwnsDelta ? [
    "Owned by " + epic + " — see [[backlog/" + epicDir + "/epic#Behavioral delta|epic.md#Behavioral delta]].",
  ] : [
    "<!-- External user/operator contract only: strictly NO Python classes, methods, DTOs, or IODA layers. -->",
    "<!-- Write \"None (internal slice).\" for pure refactors/internal slices, or list ADDED / MODIFIED / REMOVED blocks: -->",
    "",
    "### <Guarantee title>",
    "- **Spec:** `doc/specs/<capability>.md`",
    "- **Operation:** `ADDED`",
    "",
    "The system MUST ...",
    "",
    "#### Scenario: <Scenario name>",
    "- **WHEN** ...",
    "- **THEN** ...",
  ]),
  "",
  "## Task requirements",
  "",
  "### FR-1: Requirement name",
  "",
  "Description: what exactly the system must do.",
  "",
  "**Acceptance criteria:**",
  "- [ ] Criterion 1",
  "- [ ] Criterion 2",
  "",
  "## Constraints & assumptions",
  "",
  "- **Constraint:**",
  "- **Assumption:**",
  "",
  "## Out of scope",
  "",
  "- "
].join("\n");

const design = [
  "---",
  "id: " + id,
  "doc: design",
  "updated: " + today,
  "plan_needed: yes",
  "---",
  "",
  "# " + id + ": " + title + " — Design",
  "",
  "← [[" + folder + "/task|Back to task]] | [[" + folder + "/requirements|Requirements]]",
  "",
  "## Solution overview",
  "",
  "One paragraph: the chosen approach and why (reference requirements instead of restating Context / Out of scope).",
  "",
  "## Architecture",
  "",
  "<!-- Include a mermaid diagram only when >=2 components interact in a non-obvious way; omit on small local edits. -->",
  "",
  "## Key decisions",
  "",
  "### Decision 1: Name",
  "",
  "**Context:** what problem we are solving (FR-N).",
  "**Options:** Option A / Option B",
  "**Choice:** Option A, because... (ADR candidate: yes/no)",
  "",
  "## Interfaces",
  "",
  "Concrete method signatures, DTO shapes, tool/skill contracts, or exact user-visible strings.",
  "",
  "## System impact",
  "",
  "Canonical artifact inventory (used directly by `create-plan`, `implement-task`, and `review-task`).",
  "<!-- Include a doc/design/<subsystem>.md row if a cross-cutting protocol changes; doc/specs/* is synced at close-task from Behavioral delta. -->",
  "",
  "| Path / class | IODA | Op | Change | FR |",
  "|--------------|------|----|--------|----|",
  "| <yoda/...> | Integration / Core / Provider / Portal / Data / API | create / edit / delete / rename | summary of change | FR-N |",
  "",
  "Protocol docs (`doc/design/*`): none affected.",
  "",
  "## Open questions",
  "",
  "None."
].join("\n");

const plan = [
  "---",
  "id: " + id,
  "doc: plan",
  "updated: " + today,
  "last_step: ",
  "branch: ",
  "---",
  "",
  "# " + id + ": " + title + " — Implementation plan",
  "",
  "← [[" + folder + "/task|Back to task]] | [[" + folder + "/requirements|Requirements]] | [[" + folder + "/design|Design]]",
  "",
  "## Context to load",
  "",
  "- [[" + folder + "/requirements|requirements]] — Behavioral delta and FR-1…FR-N",
  "- [[" + folder + "/design|design]] — «Interfaces», «Key decisions», and «System impact» (canonical file inventory)",
  "- AGENTS.md (IODA + coding guidelines), coding_behavior.md",
  ...(inEpic ? ["- [[backlog/" + epicDir + "/epic|" + epic + "]] + its master design — Delivery profile & cross-task anchors"] : []),
  "- <!-- Target yoda/ and tests/ files, ADRs, runbooks — as needed -->",
  "",
  "## Pre-flight",
  "",
  "- [ ] Working tree has no unrelated edits (`git status`; task/epic `*.md` docs are allowed)",
  ...(inEpic
    ? [epicStrategy === "epic-branch"
        ? "- [ ] On shared epic branch `" + epicBranch + "` (resolve from epic `Delivery profile`; create from `main` only on the first task)"
        : "- [ ] On target branch resolved from epic `Delivery profile` (`" + epicStrategy + "`)"]
    : ["- [ ] On feature branch `<branch from frontmatter>` (create from `main` on first start)"]),
  "- [ ] Baseline tests green: `.venv/bin/python -m pytest`",
  "",
  "## Stages",
  "",
  "### Stage 1: Name",
  "",
  "**Goal:** verifiable slice that ends in a green suite.",
  "",
  "- [ ] **1.1** Short step name",
  "  - Files: <paths>",
  "  - Action: 1–3 concise sentences citing IODA category + [[" + folder + "/design#Interfaces|Interfaces]] / [[" + folder + "/design#Decision 1: Name|Decision 1]] (do not paste method bodies or test code)",
  "  - Verify: TDD (red → green) — `.venv/bin/python -m pytest tests/test_x.py -k test_y`",
  "  - Commit: `feat(" + id + "): 1.1 <subject>`",
  "",
  "**Checkpoint Stage 1:** `.venv/bin/python -m pytest`",
  "",
  "<!-- Land unit/integration tests and doc updates inside the stage that introduces the behavior. Add a final integration stage ONLY when cross-stage checks cannot run earlier. Add a Stage dependencies mermaid ONLY when stages branch in parallel. -->",
  "",
  "## FR coverage",
  "",
  "| FR | Steps | Tests / check |",
  "|----|-------|---------------|",
  "| FR-1 | 1.1 | `tests/test_x.py::test_y` |",
  "",
  "## Rollback & risks",
  "",
  "- Code-only: `git revert` (add persistent-state cleanup or non-trivial runtime risks only when applicable).",
  "",
  "## Definition of Done",
  "",
  "- [ ] All plan steps checked",
  "- [ ] All FR acceptance criteria covered by tests and passing",
  "- [ ] Full suite green: `.venv/bin/python -m pytest`",
  "- [ ] IODA + coding guidelines (AGENTS.md) respected",
  ""
].join("\n");

const review = [
  "---",
  "id: " + id,
  "doc: review",
  "updated: " + today,
  "verdict: ",
  "pytest: ",
  "---",
  "",
  "# " + id + ": " + title + " — Review",
  "",
  "← [[" + folder + "/task|Back to task]] | [[" + folder + "/design|Design]] | [[" + folder + "/plan|Plan]]",
  "",
  "Filled by **review-task**. Handoff to **implement-task** (`verdict: fix`) or **close-task** (`pass` / `pass-with-follow-ups` / `waived`).",
  "",
  "## Scope",
  "",
  "<!-- Diff summary: N files; key paths -->",
  "",
  "## FR matrix",
  "",
  "| FR | Code | Test | Status |",
  "|----|------|------|--------|",
  "| FR-1 | | | pass / weak / gap |",
  "",
  "## Findings",
  "",
  "<!-- One bullet per finding. Status: open | fixed. -->",
  "",
  "- [ ] **High/Medium/Low/Info** — `path` / symbol — why (FR-N / plan step) — `open`",
  "",
  "## Follow-ups",
  "",
  "<!-- For pass-with-follow-ups / Low-Info carry-overs for close-task -->",
  "",
  "- ",
  "",
  "## History",
  "",
  "| Date | Verdict | Note |",
  "|------|---------|------|",
  "| | | |"
].join("\n");

await tp.file.create_new(requirements, "requirements", false, folder);
await tp.file.create_new(design,       "design",       false, folder);
await tp.file.create_new(plan,         "plan",         false, folder);
await tp.file.create_new(review,       "review",       false, folder);

tR += [
  "---",
  "id: " + id,
  "epic: " + epic,
  'title: "' + title + '"',
  "status: todo",
  "priority: medium",
  "size: ",
  "created: " + today,
  "updated: " + today,
  "tags: []",
  "---",
  "",
  "# " + id + ": " + title,
  "",
  "## Description",
  "",
  "One paragraph: what needs to be done and why.",
  "",
  ...(inEpic ? [
    "## Epic",
    "",
    "Part of [[backlog/" + epicDir + "/epic|" + epic + "]] — read the epic (decomposition, Delivery profile) and its master design first for cross-task context.",
    "",
    "## Master design",
    "",
    "<!-- Anchors this task implements, from epic decomposition (create-epic): -->",
    "- [[backlog/" + epicDir + "/design#Section]]",
    "",
  ] : []),
  "## Scope boundary",
  "",
  "**In scope:**",
  "- ",
  "",
  "**Out of scope:**",
  "- ",
  "",
  "## Related documents",
  "",
  "- [[" + folder + "/requirements|requirements]] — requirements and acceptance criteria",
  "- [[" + folder + "/design|design]] — architectural solution",
  "- [[" + folder + "/plan|plan]] — implementation plan",
  "- [[" + folder + "/review|review]] — plan-compliance gate (verdict + findings)",
  ...(inEpic ? ["- [[backlog/" + epicDir + "/epic|" + epic + "]] — epic decomposition and master design"] : []),
  "",
  "## Dependencies",
  "",
  "- Depends on: <!-- [[TASK-XXX]] -->",
  "- Blocks: <!-- [[TASK-XXX]] -->",
  "",
  "## Notes",
  "",
  "<!-- Short operational notes, decisions made on the fly -->"
].join("\n");
%>
