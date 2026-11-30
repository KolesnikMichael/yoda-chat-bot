---
id: TASK-026
doc: requirements
updated: 2026-11-30
---

# TASK-026: summary skills extraction — Requirements

← [[backlog/TASK-026-summary-skills-extraction/task|Back to task]]

## Context

Compressions of grounded-delivery turns persist empty capability tags, so a `skills` filter on on-demand recall misses those chunks and the recall workflow drops the filter on retry. New compressions must store a closed capability vocabulary, and the recall skill must be taught that same vocabulary. Telegram replies stay free of skill, tool, and storage names. Standalone task (no epic delivery profile). Already-stored summary rows and the conversation-stash schema stay as they are.

## Behavioral delta

None (internal slice).

## Task requirements

### FR-1: Attach closed capability tags at delivery

`DeliveryCore` derives a sorted unique capability-tag list from typed delivery data. `Mind` stores that list on the `task_result` `Message`. Prompt text of `GROUNDED DELIVERY:` stays as it is today.

Closed vocabulary written on new deliveries:

`retrieve_information`, `schedule_work`, `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, `recall_history`.

**Acceptance criteria:**

- [ ] `DeliveryPayload` carries `scheduled_operation: UserOperation | None = None`. `DeliveryCore.build_payload` copies it from a success `ExecutionOutcome.scheduled_operation` and leaves it `None` for failure, clarification, and `StaticMessageDelivery`.
- [ ] A pure `DeliveryCore` function reads `status`, `operation`, and `scheduled_operation` on the payload (not `build_instruction` text and not `facts` strings) and returns a sorted unique list: include each of those operation values when status is `success` or `failure` and the value is in the closed vocabulary; omit `requested_work` and `deliver_stored_message`; status `clarification` yields `[]`.
- [ ] Representative results: success or failure `retrieve_information` → `["retrieve_information"]`; success `schedule_work` with no `scheduled_operation` → `["schedule_work"]`; success `schedule_work` plus `scheduled_operation=retrieve_information` → `["retrieve_information", "schedule_work"]`; success `schedule_work` plus `scheduled_operation=requested_work` → `["schedule_work"]`; success or failure `requested_work` → `[]`; success `deliver_stored_message` → `[]`; clarification → `[]`; success `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, or `recall_history` → that single token.
- [ ] `DeliveryCore.build_instruction` does not gain a tag clause. A success dynamic job still places `operation=<value>` in the header and `scheduled_operation=<value>` only inside the existing facts JSON.
- [ ] `Message.capability_tags: list[str]` defaults to `[]`. `Mind._deliver_via_core` passes the derived list through `MemoryProvider.append_message` → `MemoryCore.add_conversation_line` → `Conversation.add_message` onto the `task_result` message. Callers that omit the argument store `[]`.
- [ ] `Message.to_llm_dict` for a tagged `task_result` is exactly `{"role": <role>, "content": <text>}`.
- [ ] Stash round-trip preserves `capability_tags`. A stashed message dict without that key restores as `[]`. `CONVERSATION_STASH_SCHEMA_VERSION` stays `3`.

### FR-2: Union delivery tags into summary skills

`SummarizerCore.extract_skills` unions non-blank `capability_tags` on `task_result` messages with tokens from the existing `Tools used:` clause. The legacy clause parser stays for pre-change lines still in the live window.

**Acceptance criteria:**

- [ ] A `task_result` with `capability_tags=["schedule_work", "retrieve_information"]` and no `Tools used:` clause yields `["retrieve_information", "schedule_work"]`.
- [ ] Tags `["retrieve_information"]` plus `Tools used: web_search.` yield `["retrieve_information", "web_search"]`. A token present in both sources appears once. The result is sorted.
- [ ] `Tools used: none`, a missing clause, empty `capability_tags`, blank tag strings, and messages whose kind is not `task_result` contribute nothing.
- [ ] A `task_result` whose text contains `operation=retrieve_information` or `GROUNDED DELIVERY:` and whose `capability_tags` is empty yields `[]` when no `Tools used:` clause is present.
- [ ] Existing legacy `extract_skills` cases (named tools, `none`, absent clause, sorted union) still pass. `extract_skills` does not drop legacy clause tokens that sit outside the closed vocabulary.

### FR-3: Teach the recall skill the same vocabulary

`yoda/mind/agent/skills/specs/recall_conversation.md` names the closed vocabulary as the only `skills` tokens the executor may pass. `SummaryStoreCore` match semantics stay case-insensitive exact token equality.

**Acceptance criteria:**

- [ ] The skill spec lists exactly `retrieve_information`, `schedule_work`, `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, and `recall_history` as allowed `skills` values.
- [ ] The spec does not list legacy skill or tool names as allowed `skills` tokens, and it does not instruct the executor to speak those tokens in the user-visible answer.
- [ ] `skills` remains an optional soft filter. On zero hits the workflow still retries once with the soft filters removed and does not retry further.
- [ ] `SummaryStoreCore.filter_and_select_hits` still matches `skills` by case-insensitive exact token (OR within the list, AND with other active dimensions). A hit stored as `retrieve_information` matches `Retrieve_Information` and does not match `schedule_work`.

### FR-4: Update the mechanical-extraction protocol

The "Skill names in task results" paragraph in `doc/design/chat-context-management.md` matches the tag rules above.

**Acceptance criteria:**

- [ ] That paragraph states that new compressions take capability tags carried on `task_result` messages for `success` and `failure`, limited to the closed vocabulary, and that a legacy `Tools used:` clause in the live window is still read.
- [ ] It states that grounded-delivery prompt text is not parsed for tags, and that clarification, `requested_work`, and reminder fire (`deliver_stored_message`) contribute none.
- [ ] It states that summary rows already stored are left unchanged.

## Constraints & assumptions

- **Constraint (IODA):** Tag policy lives in `DeliveryCore`. `Mind` only forwards the list into memory append. `SummarizerCore` only reads `Message.capability_tags` and the legacy clause. No Operation calls another Operation.
- **Constraint (ADR-004):** Operation identity is not recovered from `GROUNDED DELIVERY:` display text. That prompt does not gain skill, tool, or tag names.
- **Constraint (ADR-000):** Capability tags are not user content. Attaching them does not log message text above debug.
- **Constraint (upgrade):** Adding `capability_tags` with a default loads old Redis stash payloads. New Chroma writes use the closed vocabulary. Existing Chroma rows are not rewritten. `CONVERSATION_STASH_SCHEMA_VERSION` stays `3`.
- **Constraint (failure shape):** `ExecutionOutcome` failure forbids `scheduled_operation`, so a failure tag is the operation alone when it belongs to the closed vocabulary.
- **Assumption:** The message field name is `capability_tags: list[str]`, default `[]`. (FR-1, FR-2)
- **Assumption:** `DeliveryPayload.scheduled_operation` is the typed second tag. `build_instruction` keeps emitting it only inside the facts JSON it already builds. (FR-1)
- **Assumption:** The tag list is unique and ordered by Python's default string sort. (FR-1, FR-2)
- **Assumption:** `extract_skills` does not apply a second allow-list, so legacy `Tools used:` tokens still persist. Blank tag strings are ignored. (FR-2)

## Out of scope

- Backfilling Chroma rows already stored with `skills=""` or with legacy skill or tool names.
- Re-introducing tool or skill names into `GROUNDED DELIVERY:` text.
- Renaming the summary `skills` field, changing filter semantics, bumping the conversation-stash schema, or adding `settings.json` / CLI surface.
- A new guarantee in `doc/specs/`. `doc/specs/conversation-memory.md` already requires optional capability filters and forbids exposing internal names in recall replies.
