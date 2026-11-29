---
title: "Privacy, user isolation, and personal data management"
updated: 2026-11-29
tags:
  - specs
  - privacy
  - security
---

# Privacy, user isolation, and personal data management

## Purpose

Defines the bot's privacy posture for user messages and derived memory, architectural isolation boundaries between users and chats, and the user-facing workflows for inspecting and permanently erasing stored personal data.

## Guarantees

### Raw message persistence minimization and log hygiene

Live verbatim user messages MUST reside in process memory during normal operation and MUST NOT be written to persistent databases, vector stores, or durable chat logs, with the sole exception of the temporary Redis conversation stash written on graceful shutdown and deleted immediately upon next startup restore. Externalized vector collections MUST store only derived summary narratives and topic/capability metadata (with sensitive PII/secrets redacted as `[REDACTED]`), structured user profiles MUST store only extracted facts and preferences (omitting redactable PII entirely), chat audit logs MUST record event metadata (timestamps, counts, deterministic summary IDs) without message text, and production `INFO` / `WARNING` / `ERROR` logs MUST NOT emit user message bodies, profile contents, or raw tool outputs.

#### Scenario: Normal message exchange writes no raw dialogue to persistent storage
- **WHEN** a user exchanges messages with the bot during normal uptime
- **THEN** Redis updates only lightweight user/chat metadata (such as last-active timestamps) and stores no verbatim message replicas on disk

#### Scenario: Production telemetry omits user message content
- **WHEN** routing, skill execution, or delivery emits `INFO` or `WARNING` diagnostic log lines
- **THEN** the log entries contain stage names, outcome categories, model IDs, and prompt hashes without any user-authored text

### Architectural user and chat isolation

The system MUST isolate conversations per chat, participant profiles per `(user, chat)` pair, scheduled job listings per chat, and externalized summary collections per chat (`<collection_prefix><chat_id>`). One user MUST NOT be able to inspect another user's private profile, read another chat's history or summaries, cancel jobs in another chat, or use the bot to relay messages to other users. Shared multi-user context is permitted strictly within a group chat in which those users participate, and MUST NOT leak private-chat data or profiles from other chats.

#### Scenario: Private profile facts do not leak into unrelated chats
- **GIVEN** user A shared personal facts in their private chat with the bot
- **WHEN** user B in their own private chat asks what the bot knows about user A
- **THEN** the bot has no access to user A's private profile or conversation and discloses nothing about user A

### Personal data inspection across chats

When a user asks what personal data the bot stores about them or requests a data export, the system MUST retrieve and clearly present all persisted records scoped to that requesting user ID: their global user record, private-chat metadata, every `(user, chat)` profile belonging to them across chats, and all active scheduled jobs created by them (or inform them if no stored data exists).

#### Scenario: User inspects all stored personal data
- **GIVEN** a user has stored profiles in two chats and one active reminder
- **WHEN** the user asks `"Show everything you store about me"`
- **THEN** the bot presents their user record, both chat-scoped profiles, and the active scheduled job without exposing any other user's records

### Confirmed personal data erasure including private summaries

When a user asks to delete all their personal data or be forgotten, the system MUST first warn the user that erasure is permanent — detailing both what will be erased (profile, preferences, scheduled jobs, private-chat metadata, live private-chat dialogue, and private-chat summary narratives stored for recall) and what will remain untouched (shared group-chat history and group-chat summary collections) — and MUST wait for explicit confirmation before deleting anything.

Once confirmed, the system MUST:
1. Delete the user's global user record and all `(user, chat)` profiles belonging to that user across all chats.
2. Cancel in the scheduler and delete metadata for all active scheduled jobs created by that user.
3. Delete the user's private-chat metadata in Redis, drop their in-memory private-chat conversation, and delete their private-chat summary collection (`<collection_prefix><user_id>`, succeeding cleanly when no private summary collection exists).
4. Leave shared group-chat conversations, group-chat metadata, and group-chat summary collections intact.

If deleting the private-chat summary collection fails due to a storage error, the operation MUST fail safely rather than falsely confirming complete erasure. If the user declines the confirmation prompt, the system MUST leave all stored data intact.

#### Scenario: Erasure requires confirmation before removing data
- **WHEN** a user says `"Delete all my personal data"`
- **THEN** no records are deleted yet, and the bot asks for confirmation while stating that private data and private summaries will be erased whereas group-chat history and group-chat summary collections are preserved

#### Scenario: Confirmed erasure removes private data and private summary collection while preserving groups
- **GIVEN** a user has a private chat with flushed vector summaries, a group-chat profile, a group chat with flushed vector summaries, and an active reminder, and has just been shown the erasure warning
- **WHEN** the user confirms deletion
- **THEN** the user record, all of that user's profiles, their scheduled reminder, their in-memory and Redis private-chat state, and their private-chat vector summary collection are deleted, while the group chat's history and group-chat vector summary collection remain intact

#### Scenario: Declining confirmation preserves all user data
- **GIVEN** the bot has asked the user to confirm permanent personal data deletion
- **WHEN** the user declines
- **THEN** all profiles, scheduled jobs, private-chat history, and summary collections remain untouched
