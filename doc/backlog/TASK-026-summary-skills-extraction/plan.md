---
id: TASK-026
doc: plan
updated: 2026-11-30
last_step: 5.2
branch: feat/TASK-026-summary-skills-extraction
---

# TASK-026: summary skills extraction — Implementation plan

← [[backlog/TASK-026-summary-skills-extraction/task|Back to task]] | [[backlog/TASK-026-summary-skills-extraction/requirements|Requirements]] | [[backlog/TASK-026-summary-skills-extraction/design|Design]]

## Context to load

- [[backlog/TASK-026-summary-skills-extraction/requirements|requirements]] — Behavioral delta (`None (internal slice).`) and FR-1…FR-4
- [[backlog/TASK-026-summary-skills-extraction/design|design]] — [[backlog/TASK-026-summary-skills-extraction/design#Interfaces|Interfaces]], [[backlog/TASK-026-summary-skills-extraction/design#Key decisions|Key decisions]], [[backlog/TASK-026-summary-skills-extraction/design#System impact|System impact]]
- AGENTS.md (IODA + coding guidelines), coding_behavior.md
- [[mind/agent/AGENTS|yoda/mind/agent/AGENTS.md]] — DeliveryCore boundary
- [[design/decisions/ADR-004-evidence-gated-capability-agnostic-completion|ADR-004]] — delivery text stays capability-agnostic
- [[design/chat-context-management#Skill names in task results|chat-context-management § Skill names in task results]]
- [[design/agent-grounded-outcomes|agent-grounded-outcomes]] — `GROUNDED DELIVERY:` wording stays as written
- `yoda/mind/agent/data/outcome_data.py`, `yoda/mind/agent/core/delivery_core.py`
- `yoda/mind/memory/data/message.py`, `yoda/mind/memory/data/conversation.py`, `yoda/mind/memory/memory.py`, `yoda/mind/memory/summarizer.py`
- `yoda/mind/mind.py`, `tests/fakes.py`
- `yoda/mind/agent/skills/specs/recall_conversation.md`
- `tests/test_delivery_core.py`, `tests/test_memory_operation.py`, `tests/test_mind_agent_pipeline.py`, `tests/test_summarizer.py`, `tests/test_summary_store_core.py`

## Pre-flight

- [x] Working tree has no unrelated edits (`git status`; task `*.md` docs are allowed)
- [x] On feature branch `feat/TASK-026-summary-skills-extraction` (create from `main` on first start)
- [x] Baseline tests green: `.venv/bin/python -m pytest`
- [x] `CONVERSATION_STASH_SCHEMA_VERSION` in `yoda/mind/memory/memory.py` is `3` (leave it at 3)

## Stages

### Stage 1: Delivery tag projection

**Goal:** `DeliveryPayload` carries typed `scheduled_operation`, and `DeliveryCore.capability_tags` returns the sorted closed-vocabulary list. Instruction text stays as it is. Suite green.

- [x] **1.1** Failing tests for payload copy and tag projection
  - Files: `tests/test_delivery_core.py`
  - Action: Add failing tests `test_build_payload_copies_scheduled_operation_on_success_only`, `test_capability_tags_representative_table`, and `test_success_task_job_instruction_keeps_scheduled_operation_in_facts_json` covering the representative table and the success-task-job header/JSON invariant in [[backlog/TASK-026-summary-skills-extraction/design#Interfaces|Interfaces]] and [[backlog/TASK-026-summary-skills-extraction/design#Decision 3: Typed scheduled_operation is not a new instruction field|Decision 3]].
  - Verify: `.venv/bin/python -m pytest tests/test_delivery_core.py -k "scheduled_operation or capability_tags" -q` (red until 1.2)
  - Commit: `test(TASK-026): 1.1 capability tag projection tests`

- [x] **1.2** Project tags from the typed payload
  - Files: `yoda/mind/agent/data/outcome_data.py`, `yoda/mind/agent/core/delivery_core.py`
  - Action: (Data) append `scheduled_operation: UserOperation | None = None` as the last field of frozen `DeliveryPayload`. (Core) add module-private `_CLOSED_CAPABILITY_TAGS` and `DeliveryCore.capability_tags` per [[backlog/TASK-026-summary-skills-extraction/design#Decision 1: Method name DeliveryCore.capability_tags|Decision 1]] and [[backlog/TASK-026-summary-skills-extraction/design#Decision 2: One private allow-list; exclusions are absence|Decision 2]]; `_success_payload` copies `outcome.scheduled_operation`. `build_instruction` does not read the new field.
  - Verify: `.venv/bin/python -m pytest tests/test_delivery_core.py -k "scheduled_operation or capability_tags" -q`
  - Commit: `feat(TASK-026): 1.2 project capability tags from delivery payload`

**Checkpoint Stage 1:** `.venv/bin/python -m pytest`

### Stage 2: Persist tags on the message

**Goal:** The `task_result` message stores a copied tag list. Omission and an old stash dict yield `[]`. `to_llm_dict` stays role and content. Suite green.

- [x] **2.1** Failing tests for storage, llm dict, and stash
  - Files: `tests/test_memory_operation.py`
  - Action: Add failing tests `test_omitted_capability_tags_stores_empty_list`, `test_capability_tags_stash_roundtrip_and_missing_key`, `test_tagged_task_result_to_llm_dict_is_role_and_content`, and `test_conversation_stash_schema_version_stays_3` per [[backlog/TASK-026-summary-skills-extraction/design#Decision 4: Optional argument, copied once, no stash bump|Decision 4]] and [[backlog/TASK-026-summary-skills-extraction/design#Interfaces|Interfaces]].
  - Verify: `.venv/bin/python -m pytest tests/test_memory_operation.py -k "capability_tags or stash_schema_version_stays_3" -q` (red until 2.2)
  - Commit: `test(TASK-026): 2.1 capability tag persistence tests`

- [x] **2.2** Copy the list through the append chain
  - Files: `yoda/mind/memory/data/message.py`, `yoda/mind/memory/data/conversation.py`, `yoda/mind/memory/memory.py`, `tests/fakes.py`
  - Action: (Data) add last-field `Message.capability_tags` via `field(default_factory=list)` and leave `to_llm_dict` as it is. (Data / Core / Provider) add kw-only `capability_tags: list[str] | None = None` on `Conversation.add_message`, `MemoryCore.add_conversation_line`, `MemoryProvider.append_message`, and `FakeMemoryProvider.append_message`; `add_message` stores `list(capability_tags or [])` and the others only forward it. Stash helpers, `CONVERSATION_STASH_SCHEMA_VERSION`, and `append_conversation_line` stay as they are ([[backlog/TASK-026-summary-skills-extraction/design#Decision 4: Optional argument, copied once, no stash bump|Decision 4]]).
  - Verify: `.venv/bin/python -m pytest tests/test_memory_operation.py -k "capability_tags or stash_schema_version_stays_3" -q`
  - Commit: `feat(TASK-026): 2.2 store capability tags on messages`

**Checkpoint Stage 2:** `.venv/bin/python -m pytest`

### Stage 3: Wire delivery

**Goal:** `Mind` stores the derived list on the `task_result` append. Clarification, reminder fire, and the assistant reply stay untagged. Suite green.

- [x] **3.1** Failing pipeline assertions
  - Files: `tests/test_mind_agent_pipeline.py`
  - Action: Extend `test_agent_task_stores_grounded_delivery_instruction`, `test_agent_clarification_has_no_success_claims`, and `test_deliver_scheduled_reminder_prohibits_live_recomputation` so success `retrieve_information` stores `["retrieve_information"]`, clarification and reminder fire store `[]`, and `Tools used:` stays absent ([[backlog/TASK-026-summary-skills-extraction/design#Interfaces|Interfaces]]).
  - Verify: `.venv/bin/python -m pytest tests/test_mind_agent_pipeline.py -k "grounded_delivery_instruction or clarification_has_no_success or scheduled_reminder_prohibits" -q` (red until 3.2)
  - Commit: `test(TASK-026): 3.1 delivery wiring tests`

- [x] **3.2** Pass the derived list from Mind
  - Files: `yoda/mind/mind.py`
  - Action: (Integration) In `Mind._deliver_via_core`, pass `capability_tags=DeliveryCore.capability_tags(payload)` on the `task_result` `append_message`. The assistant append in `_reply_and_send` omits the argument. `ObservingMind._deliver_via_core` stays as it is ([[backlog/TASK-026-summary-skills-extraction/design#Decision 1: Method name DeliveryCore.capability_tags|Decision 1]]).
  - Verify: `.venv/bin/python -m pytest tests/test_mind_agent_pipeline.py -k "grounded_delivery_instruction or clarification_has_no_success or scheduled_reminder_prohibits" -q`
  - Commit: `feat(TASK-026): 3.2 pass capability tags at delivery`

**Checkpoint Stage 3:** `.venv/bin/python -m pytest`

### Stage 4: Union tags into summary skills

**Goal:** `extract_skills` unions message tags with the legacy clause. Existing legacy cases still pass. Suite green.

- [x] **4.1** Failing extract_skills cases
  - Files: `tests/test_summarizer.py`
  - Action: Add failing tests `test_extract_skills_capability_tags_sorted`, `test_extract_skills_unions_tags_with_legacy_clause`, `test_extract_skills_ignores_blank_tags_and_non_task_result`, and `test_extract_skills_ignores_grounded_delivery_text` for the FR-2 invariants in [[backlog/TASK-026-summary-skills-extraction/design#Interfaces|Interfaces]]. The four existing `extract_skills` tests stay as they are.
  - Verify: `.venv/bin/python -m pytest tests/test_summarizer.py -k extract_skills -q` (red until 4.2)
  - Commit: `test(TASK-026): 4.1 extract_skills tag union tests`

- [x] **4.2** Union stripped tags with the clause parser
  - Files: `yoda/mind/memory/summarizer.py`
  - Action: (Core) In `SummarizerCore.extract_skills`, for `kind == "task_result"` only, add each stripped non-blank `capability_tags` entry before the existing `Tools used:` parse so a tagged line with no clause still contributes, then return `sorted` of one set. Apply no second allow-list and do not read `operation=` from text ([[backlog/TASK-026-summary-skills-extraction/design#Decision 5: extract_skills unions; it does not re-filter|Decision 5]]).
  - Verify: `.venv/bin/python -m pytest tests/test_summarizer.py -k extract_skills -q`
  - Commit: `feat(TASK-026): 4.2 union capability tags into summary skills`

**Checkpoint Stage 4:** `.venv/bin/python -m pytest`

### Stage 5: Recall vocabulary and protocol

**Goal:** The recall skill names the same six tokens, match semantics stay case-insensitive exact equality, and the protocol paragraph matches the tag rules. Suite green.

- [x] **5.1** Teach the skill spec and lock the match case
  - Files: `yoda/mind/agent/skills/specs/recall_conversation.md`, `tests/test_summary_store_core.py`
  - Action: Rewrite workflow steps 1 and 3 to the wording in [[backlog/TASK-026-summary-skills-extraction/design#Interfaces|Interfaces]]. Step 2's single retry and the examples stay as they are. Add `test_filter_and_select_hits_closed_vocabulary_skills_case_insensitive`: a hit stored as `retrieve_information` matches `Retrieve_Information` and does not match `schedule_work`. `SummaryStoreCore` and `RecallConversationTool` stay as they are.
  - Verify: `.venv/bin/python -m pytest tests/test_summary_store_core.py -k test_filter_and_select_hits_closed_vocabulary_skills_case_insensitive -q && .venv/bin/python -c "from pathlib import Path; t=Path('yoda/mind/agent/skills/specs/recall_conversation.md').read_text(); assert all(s in t for s in ('retrieve_information','schedule_work','create_picture','manage_scheduled_jobs','manage_user_data','recall_history','Pass no other','Do not put','Do not retry more than once'))"`
  - Commit: `docs(TASK-026): 5.1 recall skill closed vocabulary`

- [x] **5.2** Update the mechanical-extraction paragraph
  - Files: `doc/design/chat-context-management.md`
  - Action: Replace the skills sentences in § "Skill names in task results" with the paragraph in [[backlog/TASK-026-summary-skills-extraction/design#Interfaces|Interfaces]], keeping the `participants` sentence and the closing soft-filter sentence ([[backlog/TASK-026-summary-skills-extraction/requirements#FR-4: Update the mechanical-extraction protocol|FR-4]]).
  - Verify: `.venv/bin/python -c "from pathlib import Path; t=Path('doc/design/chat-context-management.md').read_text(); assert 'New compressions take capability tags carried on' in t and 'still in the live window is still read' in t and 'Grounded-delivery prompt text is not parsed for tags' in t and 'Summary rows already stored are left unchanged' in t and 'is parsed from' not in t"`
  - Commit: `docs(TASK-026): 5.2 skill-name extraction protocol`

**Checkpoint Stage 5:** `.venv/bin/python -m pytest`

## FR coverage

| FR | Steps | Tests / check |
|----|-------|---------------|
| FR-1 | 1.1, 1.2, 2.1, 2.2, 3.1, 3.2 | `tests/test_delivery_core.py` (`scheduled_operation`, `capability_tags`); `tests/test_memory_operation.py` (omit, stash, `to_llm_dict`, schema 3); `tests/test_mind_agent_pipeline.py` (success `retrieve_information`, clarification, reminder) |
| FR-2 | 4.1, 4.2 | `tests/test_summarizer.py -k extract_skills` (tag sort, legacy union, blanks, unparsed delivery text; four legacy tests stay) |
| FR-3 | 5.1 | `recall_conversation.md` workflow steps 1 and 3; `tests/test_summary_store_core.py::test_filter_and_select_hits_closed_vocabulary_skills_case_insensitive` |
| FR-4 | 5.2 | `doc/design/chat-context-management.md` § "Skill names in task results" |

## Rollback & risks

- Code-only: `git revert`.
- Stash schema stays `3`. Restore keeps known `Message` fields, so a reverted build drops `capability_tags` on load. No Redis rewrite.
- Existing Chroma summary rows are not rewritten. Revert needs no collection cleanup.

## Definition of Done

- [x] All plan steps checked
- [x] All FR acceptance criteria covered by tests and passing
- [x] Full suite green: `.venv/bin/python -m pytest`
- [x] IODA + coding guidelines (AGENTS.md) respected
- [x] `recall_conversation.md` names the closed vocabulary and `doc/design/chat-context-management.md` § "Skill names in task results" matches design Interfaces
