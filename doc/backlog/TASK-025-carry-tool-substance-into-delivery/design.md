---
id: TASK-025
doc: design
updated: 2026-11-29
plan_needed: yes
---

# TASK-025: carry tool substance into delivery — Design

← [[backlog/TASK-025-carry-tool-substance-into-delivery/task|Back to task]] | [[backlog/TASK-025-carry-tool-substance-into-delivery/requirements|Requirements]]

## Solution overview

One paragraph: the chosen approach and why (reference requirements instead of restating Context / Out of scope).

## Architecture

<!-- Include a mermaid diagram only when >=2 components interact in a non-obvious way; omit on small local edits. -->

## Key decisions

### Decision 1: Name

**Context:** what problem we are solving (FR-N).
**Options:** Option A / Option B
**Choice:** Option A, because... (ADR candidate: yes/no)

## Interfaces

Concrete method signatures, DTO shapes, tool/skill contracts, or exact user-visible strings.

## System impact

Canonical artifact inventory (used directly by `create-plan`, `implement-task`, and `review-task`).
<!-- Include a doc/design/<subsystem>.md row if a cross-cutting protocol changes; doc/specs/* is synced at close-task from Behavioral delta. -->

| Path / class | IODA | Op | Change | FR |
|--------------|------|----|--------|----|
| <yoda/...> | Integration / Core / Provider / Portal / Data / API | create / edit / delete / rename | summary of change | FR-N |

Protocol docs (`doc/design/*`): none affected.

## Open questions

None.