---
id: TASK-025
doc: design
updated: 2026-11-27
---

# TASK-025: carry tool substance into delivery — Design

← [[backlog/TASK-025-carry tool substance into delivery/task|Back to task]] | [[backlog/TASK-025-carry tool substance into delivery/requirements|Requirements]]

## Solution overview

One paragraph: the chosen approach and why this one.

## Architecture

```mermaid
graph TD
    A[Component A] --> B[Component B]
```

## Key decisions

### Decision 1: Name

**Context:** what problem we are solving.
**Options:** Option A / Option B
**Choice:** Option A, because...

## Interfaces

### API / Public contract

Method signatures, tool schemas, or message contracts the implementer must follow.

### Data model

```
Entity { id: str, field: str }
```

## System impact

Table: file/class → IODA category → change → FR. This is the seed for the plan's «Files & artifacts».

| Path / class | IODA | Change | FR |
|--------------|------|--------|----|
| <yoda/...> | Integration / Core / Provider / Portal / Data / API | create / edit / delete | FR-N |

## Open questions

- [ ] Question 1