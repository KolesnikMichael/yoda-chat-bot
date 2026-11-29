---
id: TASK-025
epic: 
title: "carry tool substance into delivery"
status: todo
priority: medium
size: 
created: 2026-11-29
updated: 2026-11-29
tags: []
---

# TASK-025: carry tool substance into delivery

## Description

The chat model only sees grounded delivery. For `create_picture` that payload says "A picture was sent to the chat." and drops the description the executor already wrote in `summary_for_chat`. Yoda then comments on a picture he cannot describe. Fix that path so the description is what the chat model is allowed to say.

## Context (as-built baseline)

`image_to_text` returns a description into the executor loop. The executor copies it into `send_picture.summary_for_chat`. The tool puts that text in `ToolResult.output`, then sets `TerminalResultFacts.summary` to the constant `"A picture was sent to the chat."`. `send_picture` is terminal, so the loop ends. `OutcomeCore.success_from_terminal` uses that constant as `ExecutionOutcome.summary`. `DeliveryCore` copies the summary into `source_text`. `Mind` renders only that instruction for the chat model.

`search_web` is a different path. It is not terminal. The executor ends with `mode="finish"` and `final_answer`, and `OutcomeCore.success_from_finish` uses that string as the delivery summary. Search findings reach Yoda when the executor actually writes them into `final_answer`. The code does not strip them.

Other terminal tools also publish a short `safe_summary` and leave the detailed `output` inside the agent loop: `schedule_message`, `schedule_task`, `delete_user_data`.

Skill examples in `create_picture.md` and `search_web.md` show bare `{"tool_calls": ..., "reasoning": ...}` objects without `mode`. That shape is not a valid `ExecutionDecision` (`mode` is required, `extra="forbid"`). It is a separate executor-parse issue, not the delivery drop.

## Scope boundary

**In scope:**
- The picture description that the executor placed in `summary_for_chat` becomes the grounded-delivery `source_text` (or an equivalent authorized field). That description is the authorized meaning of this outcome: the chat model may talk about what was drawn by rephrasing it. The constant "A picture was sent to the chat." does not stay beside it as a second, tighter fact. The allowed claim stays `picture_sent`.
- Claim rules stay capability-agnostic (ADR-004): no file paths, tool names, or provider details in the user-visible text.
- Tests for the picture path.

**Out of scope:**
- Rewriting the executor protocol or the skill-example JSON shape, except a one-line skill wording change required so the description is actually passed through.
- Letting the chat model invent visual details that were not in the authorized summary.

## Related documents

- [[backlog/TASK-025-carry-tool-substance-into-delivery/requirements|requirements]] — requirements and acceptance criteria
- [[backlog/TASK-025-carry-tool-substance-into-delivery/design|design]] — architectural solution
- [[backlog/TASK-025-carry-tool-substance-into-delivery/plan|plan]] — implementation plan
- [[backlog/TASK-025-carry-tool-substance-into-delivery/review|review]] — plan-compliance gate (verdict + findings)

## Dependencies

- Depends on: <!-- [[TASK-XXX]] -->
- Blocks: <!-- [[TASK-XXX]] -->

## Notes

- `summary_for_chat` is untrusted model text, same class as other `source_text`. Delivery already JSON-encodes it inside `<delivery_data trust="untrusted">`.
- Other terminal summaries are thinner than their tool `output`, but part of the meaning already arrives in `DeliveryPayload.facts`. Whether any of them join this task is a requirements and design decision:
  - `schedule_message` — summary keeps the time (`facts.schedule` too); `output` still has the reminder text.
  - `schedule_task` — summary keeps the time; facts also have `scheduled_operation`; `output` still has `description`.
  - `delete_user_data` — summary is "User data deletion completed."; `output` lists what was removed.
- `search_web` is the contrast case: it is not terminal, findings reach delivery only through `final_answer`, and the code does not strip them. If live replies are thin, check the skill's finish instruction before changing `OutcomeCore`. Skill examples that omit `mode` are a separate parse issue (see Context).
