---
id: TASK-013
doc: review
updated: 2026-11-28
verdict: pass
pytest: pass
---

# TASK-013: chroma drop on delete user data — Review

← [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/task|Back to task]] | [[backlog/archive/TASK-013-chroma-drop-on-delete-user-data/plan|Plan]]

Filled by **review-task**. Handoff to **implement-task** (`verdict: fix`) or **close-task** (`pass` / `pass-with-follow-ups` / `waived`).

## Scope

Uncommitted working tree on `main`: 13 files, +692/−84, before this review file. All nine plan **Files & artifacts** paths are present; none are missing.

Production and tests:

- `yoda/mind/memory/vector.py` — `VectorProvider.delete_collection`
- `yoda/mind/agent/tools/delete_user_data_tool.py` — required `vector_provider`; drop after Redis and `forget_conversation`
- `yoda/yoda_chat_bot.py` — same summary-store `vector_provider` passed into `DeleteUserDataTool` and `Maintenance`
- `yoda/mind/evaluation/live_evaluation.py` — `LiveRoutingEvaluation._build_tools` local no-op fake
- `tests/routing_evaluation/harness.py` — `RoutingEvaluation._build_tools` local no-op fake
- `tests/test_vector_provider.py` — four persistent-client drop tests
- `tests/test_agent_tools.py` — constructor fake plus user-id, isolation, chroma-only, and failure cases
- `yoda/mind/agent/skills/specs/manage_user_data.md` — workflow bullet and example question only
- `tests/test_skill_catalog.py` — `test_manage_user_data_delete_warning`

Same diff also updates task docs (`requirements.md`, `design.md`, `plan.md`, `task.md`). No `implementation-notes.md`. `MemoryProvider`, `Maintenance`, `SummaryStoreSettings`, `settings.json`, `encrypt` / `decrypt`, and `tests/fakes.py` are untouched. `delete_collection` is called only from `DeleteUserDataTool`, with `user_id`. Process start does not sweep collections. Group-chat collections are not dropped.

IODA: `delete_collection` stays on `VectorProvider` and does not call another Operation. The tool port calls the injected provider after Redis and `forget_conversation`. No new Integration, Core, Data, or API type. Constructor argument is required (no `None` shim). Type hints are present. Failure log is `logger.exception` with the user id and no summary document text. Success `logger.info` runs only after the drop returns.

Design Decisions 1–6 match the code: absent collection returns `False` without `get_or_create_collection`; client errors propagate from the provider and become `success=False` with `Failed to erase private chat summaries.`; summaries are named in `output` only when the bool is `True`; warning copy matches **Delete warning text**; YAML frontmatter is unchanged.

## FR matrix

| FR | Code | Test | Status |
|----|------|------|--------|
| FR-1 | `VectorProvider.delete_collection` in `yoda/mind/memory/vector.py` | `test_vector_provider_delete_collection_drops_one_chat`, `test_vector_provider_delete_collection_persists_across_clients`, `test_vector_provider_delete_collection_absent_is_noop`, `test_vector_provider_delete_collection_uses_collection_prefix`; existing `tests/test_vector_provider.py` cases cover undropped collections | pass |
| FR-2 | `DeleteUserDataTool.execute` in `yoda/mind/agent/tools/delete_user_data_tool.py` | `test_delete_user_data_removes_everything`, `test_delete_user_data_no_data`, `test_delete_user_data_missing_user_id`, `test_delete_user_data_drops_user_id_not_chat_id`, `test_delete_user_data_removes_private_collection_only`, `test_delete_user_data_chroma_only_output`, `test_delete_user_data_drop_failure_is_not_success` | pass |
| FR-3 | `yoda/yoda_chat_bot.py` `main` passes the existing `vector_provider`; `LiveRoutingEvaluation._build_tools` and `RoutingEvaluation._build_tools` pass a local `delete_collection` fake | `tests/test_routing_evaluation.py`, `tests/test_live_routing_evaluation.py`, and `tests/test_agent_tools.py` construct `DeleteUserDataTool` with a fake or a real `VectorProvider` | pass |
| FR-4 | Workflow **Delete data** bullet and example `ask_user` question in `yoda/mind/agent/skills/specs/manage_user_data.md` | `tests/test_skill_catalog.py::test_manage_user_data_delete_warning` | pass |

## Findings

None.

## Follow-ups

None.

## History

| Date | Verdict | Note |
|------|---------|------|
| 2026-11-28 | pass | As-built code matches plan FR-1…FR-4, design Decisions 1–6, and IODA. Full suite 782 passed. |
