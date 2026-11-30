---
name: recall_conversation
description: Recall earlier discussions from this chat that are no longer in the visible exchange.
public: false
purpose: Recall earlier discussions or decisions from this same chat that are absent from the current visible exchange.
when_to_use:
  - The user asks to recall, remember, or revisit an earlier discussion or decision from this chat.
do_not_use_when:
  - The user wants live or external facts.
  - The user wants a personal-data export or deletion.
  - The user wants to create, list, or cancel reminders.
  - The user asks about another chat or another person's private history.
selection_examples:
  - '"What did we decide about the garden in March?" -> use'
  - '"Какая сейчас погода?" -> do not use; search_web'
  - '"Покажи всё, что ты хранишь обо мне" -> do not use; manage_user_data'
  - '"Отмени мои напоминания" -> do not use; manage_jobs'
  - '"Напомни завтра позвонить" -> do not use; schedule_message'
  - '"What did Alice decide in her private chat?" -> do not use; unsupported cross-chat request'
required_inputs:
  query: "What earlier discussion or decision to look up, in the user's language"
tools:
  - recall_conversation
max_iterations: 4
---
# Recall conversation

## Capability guard
If the user asks for another chat, another user, or private history that is not this chat, stop with `mode="fail"` and `failure_reason="unsupported"`. Do not call tools.

## Workflow
1. Call `recall_conversation` with a semantic `query` in the user's language. Treat `from_ts`, `to_ts`, `topics`, and `skills` as optional soft filters. If you pass `skills`, every token must be one of: `retrieve_information`, `schedule_work`, `create_picture`, `manage_scheduled_jobs`, `manage_user_data`, `recall_history`. Pass no other `skills` token.
2. If a filtered call returns no matches, retry once with the soft filters removed. Do not retry more than once.
3. Finish with `mode="finish"` and a concise `final_answer` grounded in the tool output. If nothing matched, say you do not recall it from older history and answer only from the current chat. Do not put `skills` tokens in `final_answer`.

## Examples
{"mode":"fail","failure_reason":"unsupported","reasoning":"cross-chat private history is unsupported"}
{"mode":"call_tools","tool_calls":[{"tool_name":"recall_conversation","arguments":{"query":"garden decision in March","from_ts":"2024-03-01","to_ts":"2024-03-31","topics":["garden"]}}],"reasoning":"soft filters for the March garden discussion"}
{"mode":"call_tools","tool_calls":[{"tool_name":"recall_conversation","arguments":{"query":"garden decision in March"}}],"reasoning":"relax soft filters after no matches"}
{"mode":"finish","final_answer":"In March we decided to plant tomatoes.","reasoning":"answer from the recalled blocks"}
