---
id: TASK-026
doc: design
updated: 2026-11-30
plan_needed: yes
---

# TASK-026: summary skills extraction — Design

← [[backlog/TASK-026-summary-skills-extraction/task|Back to task]] | [[backlog/TASK-026-summary-skills-extraction/requirements|Requirements]]

## Solution overview

`DeliveryCore` keeps claim policy and, from the typed `DeliveryPayload` it already builds, projects a sorted unique capability-tag list. `Mind` forwards that list onto the `task_result` `Message` and does not change `GROUNDED DELIVERY:` text. `SummarizerCore.extract_skills` unions those tags with the legacy `Tools used:` clause; the existing comma-joined `skills` metadata path then persists the union. The recall skill spec is taught the same six tokens. `SummaryStoreCore` matching stays case-insensitive exact token equality. Old Redis stash rows load because the new message field defaults to empty and `CONVERSATION_STASH_SCHEMA_VERSION` stays `3`. Rows already in Chroma are not rewritten ([[requirements|FR-1]]–[[requirements|FR-4]]).

## Architecture

Straight pass-through. Tag policy stays in one Core; memory and the summarizer only carry or read the list. No mermaid: each hop has one caller.

| Component | IODA | Role |
|-----------|------|------|
| `DeliveryPayload.scheduled_operation` | Data | Typed second tag. Default `None`. |
| `DeliveryCore.capability_tags` | Core | Allow-list projection from `status`, `operation`, `scheduled_operation`. |
| `Message.capability_tags` | Data | Stored list. Default `[]`. Absent from `to_llm_dict`. |
| `MemoryCore.add_conversation_line` → `Conversation.add_message` | Core / Data | Copy the list onto the new message. |
| `MemoryProvider.append_message` | Provider | Forward the argument. No tag policy. |
| `Mind._deliver_via_core` | Integration | `capability_tags=DeliveryCore.capability_tags(payload)`. |
| `SummarizerCore.extract_skills` | Core | Union tags with the legacy clause. No second allow-list. |

`DeliveryCore` does not call `SummarizerCore` or `MemoryProvider`. `SummarizerCore` does not import delivery types. `append_conversation_line` is not part of this path.

## Key decisions

### Decision 1: Method name `DeliveryCore.capability_tags`

**Context:** [[requirements|FR-1]] fixes inputs, exclusions, and the sorted unique output, and leaves the method name to design.
**Options:** `capability_tags(payload)` / `build_capability_tags(payload)`.
**Choice:** `capability_tags`, because `build_payload` and `build_instruction` construct delivery artifacts and this is a projection into the message field of the same name. ADR candidate: no.

### Decision 2: One private allow-list; exclusions are absence

**Context:** Success and failure may contribute `operation` and `scheduled_operation`; `requested_work` and `deliver_stored_message` must not be stored ([[requirements|FR-1]]).
**Options:** Allow-list of the six closed tokens / denylist of the two excluded operations.
**Choice:** Module-private `_CLOSED_CAPABILITY_TAGS: frozenset[str]` in `delivery_core.py`, built from `UserOperation.<NAME>.value` for `RETRIEVE_INFORMATION`, `SCHEDULE_WORK`, `CREATE_PICTURE`, `MANAGE_SCHEDULED_JOBS`, `MANAGE_USER_DATA`, and `RECALL_HISTORY`. A value is tagged only when `payload.status` is `"success"` or `"failure"` and the value is in that set. `SummarizerCore` does not import or repeat the set, so legacy clause tokens still pass through ([[requirements|FR-2]]). ADR candidate: no.

### Decision 3: Typed `scheduled_operation` is not a new instruction field

**Context:** The second tag must be typed on the payload, and `build_instruction` must keep emitting it only inside the facts JSON it already builds ([[requirements|FR-1]], ADR-004).
**Options:** Copy the enum onto `DeliveryPayload` and leave the renderer alone / also add a header or top-level JSON key.
**Choice:** Append `scheduled_operation: UserOperation | None = None` as the last field of frozen `DeliveryPayload`. Only `_success_payload` passes `scheduled_operation=outcome.scheduled_operation` (including `None` for a message job). Clarification, failure, and `StaticMessageDelivery` omit it, so it stays `None`. `build_instruction` does not read the field. Header text stays `operation=<payload.operation.value>`. The untrusted JSON keys stay `status`, `operation`, `source_text`, `facts`. A success dynamic job still carries `scheduled_operation=<value>` only as an existing fact string. ADR candidate: no.

### Decision 4: Optional argument, copied once, no stash bump

**Context:** Callers that omit the list store `[]`, and old stash dicts have no such key ([[requirements|FR-1]]).
**Options:** Required argument on every append path / kw-only default on the `append_message` chain only.
**Choice:** Kw-only `capability_tags: list[str] | None = None` on `Conversation.add_message`, `MemoryCore.add_conversation_line`, `MemoryProvider.append_message`, and `FakeMemoryProvider.append_message`. `Conversation.add_message` stores `list(capability_tags or [])` (a new list; `None` and omission both become `[]`). `Message.capability_tags` uses `field(default_factory=list)`, which is the mutable-safe form of default `[]`, and is the last field so existing positional construction stays valid. `to_llm_dict` is not modified. `conversations_to_stash_dict` / `stash_dict_to_conversations` are not modified: `asdict` writes the key, and restore already keeps known dataclass fields and fills missing ones from defaults. `CONVERSATION_STASH_SCHEMA_VERSION` stays `3`. `append_conversation_line` does not gain the parameter. No new log line; tags and message text stay off info/warning (ADR-000). ADR candidate: no.

### Decision 5: `extract_skills` unions; it does not re-filter

**Context:** Pre-change `task_result` lines in the live window still use `Tools used:` ([[requirements|FR-2]]).
**Options:** Replace the clause parser / union both sources.
**Choice:** Keep the clause parser as it is (`none` and a missing clause contribute nothing; split on `", "`). Before that parse, for `kind == "task_result"` only, strip each `capability_tags` entry and add it when the stripped string is non-empty. Do not drop tokens outside `_CLOSED_CAPABILITY_TAGS`. Do not read `operation=` or `GROUNDED DELIVERY:` from `text`. One `set` plus `sorted` makes the union unique under Python's default string sort. Messages of any other kind contribute nothing from either source. ADR candidate: no.

## Interfaces

```python
_CLOSED_CAPABILITY_TAGS: frozenset[str]

class DeliveryCore:
    @staticmethod
    def capability_tags(payload: DeliveryPayload) -> list[str]:
        """Sorted unique values from operation and scheduled_operation.

        Empty unless payload.status is "success" or "failure".
        Keeps a value only when it is in _CLOSED_CAPABILITY_TAGS.
        Does not read payload.facts or instruction text.
        """
```

`DeliveryPayload` gains, last:

```python
scheduled_operation: UserOperation | None = None
```

Representative `capability_tags` results ([[requirements|FR-1]]):

| Payload | Result |
|---------|--------|
| success or failure `retrieve_information`, no scheduled operation | `["retrieve_information"]` |
| success `schedule_work`, scheduled operation unset | `["schedule_work"]` |
| success `schedule_work` + `scheduled_operation=retrieve_information` | `["retrieve_information", "schedule_work"]` |
| success `schedule_work` + `scheduled_operation=requested_work` | `["schedule_work"]` |
| success or failure `requested_work` | `[]` |
| success `deliver_stored_message` | `[]` |
| `status="clarification"` | `[]` |
| success `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, or `recall_history` | that single token |

Same operation on both fields yields one token. `build_instruction` for a success task job: the prefix before `<delivery_data` contains `operation=<value>` and does not contain `scheduled_operation=`; `json["facts"]` still contains `scheduled_operation=<value>`; top-level JSON keys stay `status`, `operation`, `source_text`, `facts`.

```python
@dataclass
class Message:
    ...
    capability_tags: list[str] = field(default_factory=list)

    def to_llm_dict(self) -> dict:
        # unchanged: non-summary returns {"role", "content"} only
```

```python
def add_message(..., capability_tags: list[str] | None = None) -> None: ...
def add_conversation_line(..., capability_tags: list[str] | None = None) -> tuple[Conversation, list[dict]]: ...
async def append_message(..., capability_tags: list[str] | None = None) -> tuple[Conversation, list[dict]]: ...
```

`Mind._deliver_via_core` passes `capability_tags=DeliveryCore.capability_tags(payload)` into `append_message` on the `task_result` write. The assistant reply append in `_reply_and_send` omits the argument.

`SummarizerCore.extract_skills(chunk: list[Message]) -> list[str]` invariants ([[requirements|FR-2]]):

- Tags `["schedule_work", "retrieve_information"]` and no `Tools used:` clause → `["retrieve_information", "schedule_work"]`.
- Tags `["retrieve_information"]` plus `Tools used: web_search.` → `["retrieve_information", "web_search"]`. A token in both sources appears once.
- `Tools used: none`, a missing clause, empty `capability_tags`, blank or whitespace-only tag strings, and `kind != "task_result"` add nothing.
- Text that contains `operation=retrieve_information` or `GROUNDED DELIVERY:` with empty `capability_tags` and no `Tools used:` clause → `[]`.
- Legacy named-tool, `none`, absent-clause, and sorted-union cases stay as they are. A legacy token outside the six-token set is kept.

`recall_conversation.md` workflow (steps 2's retry sentence stays; step 1 gains the vocabulary; step 3 gains the reply ban) ([[requirements|FR-3]]):

1. Call `recall_conversation` with a semantic `query` in the user's language. Treat `from_ts`, `to_ts`, `topics`, and `skills` as optional soft filters. If you pass `skills`, every token must be one of: `retrieve_information`, `schedule_work`, `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, `recall_history`. Pass no other `skills` token.
2. If a filtered call returns no matches, retry once with the soft filters removed. Do not retry more than once.
3. Finish with `mode="finish"` and a concise `final_answer` grounded in the tool output. If nothing matched, say you do not recall it from older history and answer only from the current chat. Do not put `skills` tokens in `final_answer`.

The spec examples stay as they are. They do not list legacy skill or tool names as allowed `skills` tokens. `RecallConversationTool` still forwards the model's `skills` list unchanged. `SummaryStoreCore.filter_and_select_hits` is not edited: OR within `skills` by case-insensitive exact token, AND with other active dimensions. A hit stored as `retrieve_information` matches `Retrieve_Information` and does not match `schedule_work`.

Replace the skills sentences in `doc/design/chat-context-management.md` § "Skill names in task results". Keep the `participants` sentence and the closing soft-filter sentence ([[requirements|FR-4]]):

> `participants` is the sorted set of `user_id`s on `user` messages in the chunk. New compressions take capability tags carried on `task_result` messages for success and failure, limited to `retrieve_information`, `schedule_work`, `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, and `recall_history`. A legacy `Tools used:` clause still in the live window is still read and unioned with those tags. Grounded-delivery prompt text is not parsed for tags. Clarification, `requested_work`, and reminder fire (`deliver_stored_message`) contribute none. Summary rows already stored are left unchanged. Recall treats capability tags as a soft filter.

## System impact

| Path / class | IODA | Op | Change | FR |
|--------------|------|----|--------|----|
| `yoda/mind/agent/data/outcome_data.py` — `DeliveryPayload` | Data | edit | Add last field `scheduled_operation: UserOperation \| None = None` | FR-1 |
| `yoda/mind/agent/core/delivery_core.py` — `DeliveryCore` | Core | edit | `_CLOSED_CAPABILITY_TAGS`; `_success_payload` copies `scheduled_operation`; add `capability_tags`; do not change `build_instruction` | FR-1 |
| `yoda/mind/memory/data/message.py` — `Message` | Data | edit | Add last field `capability_tags` via `default_factory=list`. Leave `to_llm_dict` as it is | FR-1 |
| `yoda/mind/memory/data/conversation.py` — `Conversation.add_message` | Data | edit | Kw-only `capability_tags`; store `list(capability_tags or [])` | FR-1 |
| `yoda/mind/memory/memory.py` — `MemoryCore.add_conversation_line` | Core | edit | Kw-only `capability_tags`; forward to `add_message`. Stash helpers and schema constant unchanged | FR-1 |
| `yoda/mind/memory/memory.py` — `MemoryProvider.append_message` | Provider | edit | Kw-only `capability_tags`; forward to `add_conversation_line` | FR-1 |
| `yoda/mind/mind.py` — `Mind._deliver_via_core` | Integration | edit | Pass `DeliveryCore.capability_tags(payload)` on the `task_result` append | FR-1 |
| `tests/fakes.py` — `FakeMemoryProvider.append_message` | — | edit | Same kw-only argument; forward it. `append_conversation_line` unchanged | FR-1 |
| `yoda/mind/memory/summarizer.py` — `SummarizerCore.extract_skills` | Core | edit | Union stripped non-blank `capability_tags` with the existing clause parser | FR-2 |
| `yoda/mind/agent/skills/specs/recall_conversation.md` | — | edit | Workflow steps 1 and 3 as in Interfaces. Examples unchanged | FR-3 |
| `doc/design/chat-context-management.md` | — | edit | Replace the skills sentences in "Skill names in task results" | FR-4 |
| `tests/test_delivery_core.py` | — | edit | `scheduled_operation` copy vs `None`; `capability_tags` representative table; instruction header/JSON invariant for a success task job | FR-1 |
| `tests/test_summarizer.py` | — | edit | FR-2 tag, union, blank, non-`task_result`, and unparsed-`operation=` cases. Legacy four tests stay | FR-2 |
| `tests/test_memory_operation.py` | — | edit | Stash round-trip keeps `capability_tags`; a message dict without the key restores `[]`; schema version stays `3`. `to_llm_dict` on a tagged `task_result` is `{"role", "content"}` only. Omitted append argument stores `[]` | FR-1 |
| `tests/test_mind_agent_pipeline.py` | — | edit | Success `retrieve_information` stores `["retrieve_information"]`; clarification and reminder fire store `[]`; `Tools used:` still absent | FR-1 |
| `tests/test_summary_store_core.py` | — | edit | Hit `skills=["retrieve_information"]` matches `Retrieve_Information` and does not match `schedule_work`. Existing legacy-token case stays | FR-3 |

Protocol docs (`doc/design/*`): `chat-context-management.md` is edited (row above). No other protocol doc is affected. `agent-grounded-outcomes.md` stays as written: `GROUNDED DELIVERY:` text and claim rules do not change.

`SummaryStoreCore`, `RecallConversationTool`, `vector.py`, `maintenance.py`, `ObservingMind._deliver_via_core`, and `append_conversation_line` are not edited. `doc/specs/*` is not edited (Behavioral delta is `None (internal slice).`).

Persistent state: old stash payloads omit `capability_tags` and restore as `[]`. New stash writes include the key. New Chroma `skills` values are whatever `extract_skills` returns after this change. Existing Chroma rows are left as stored. No `settings.json` or CLI change.

`plan_needed: yes` — four FRs and one slice, but the inventory is wider than a linear S fast-track: Data, Core, Provider, Integration, the test fake, the skill spec, and one protocol doc.

## Open questions

None.
