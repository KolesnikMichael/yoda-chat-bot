---
title: "Messaging, intake, and chat modes"
updated: 2026-11-29
tags:
  - specs
  - messaging
  - telegram
---

# Messaging, intake, and chat modes

## Purpose

Defines how the bot receives text, commands, voice notes, and photos in Telegram, groups rapid bursts per chat before responding, adapts companion replies between private and group conversations, and advertises its public capabilities honestly.

## Guarantees

### Debounced per-chat message batching

The system MUST buffer incoming updates independently per Telegram chat and reset that chat's debounce timer (`embodiment.telegram.message_batch_timeout`, default `5.0` seconds) on each arrival before processing the accumulated batch as one conversational turn. On graceful shutdown, the system MUST flush any pending batches rather than dropping buffered user messages.

#### Scenario: Rapid follow-up messages coalesce into one turn
- **GIVEN** a user sends a text message in a chat and sends a second message before the configured batch timeout elapses
- **WHEN** the reset debounce window expires without further arrivals
- **THEN** both messages are recorded in chronological order and answered as a single combined turn

#### Scenario: Pending batch flushes on graceful shutdown
- **GIVEN** a chat has buffered incoming messages whose debounce timer has not yet fired
- **WHEN** the bot process begins a graceful stop
- **THEN** the buffered batch is processed before conversation state is checkpointed

### Multimodal intake and temporary media cleanup

The system MUST accept plain text messages, standard bot commands (`/start`, `/reset`, `/settings`, `/help`) as conversational text turns, voice messages (transcribed using `mind.perception.audio.default_language` when no explicit language override applies), and single or multi-photo albums (grouped by Telegram media group ID with visual descriptions and optional caption). Empty or whitespace-only user text or transcriptions MUST be normalized to a non-empty placeholder rather than crashing or being silently dropped. Temporary downloaded audio, converted waveform files, and downloaded photo files MUST be deleted from local disk once batch processing finishes.

#### Scenario: Voice message is transcribed and cleaned up
- **WHEN** a user sends a voice note in a chat
- **THEN** the bot transcribes the audio into text for conversation and routing, responds accordingly, and removes the temporary cached audio files after the turn completes

#### Scenario: Multi-photo album merges into one intake item
- **GIVEN** a user sends a Telegram album of multiple photos sharing a media group ID, with a caption on one item
- **WHEN** the chat batch flushes
- **THEN** all photos in the album are described together alongside the shared caption as a single user turn, and the cached image files are deleted after processing

#### Scenario: Slash commands enter conversational intake
- **WHEN** a user sends `/start`, `/help`, `/reset`, or `/settings`
- **THEN** the command text is buffered and handled through normal conversational intake rather than resetting persistent stores directly

### Companion persona, language matching, and typing feedback

Before sending each outbound text reply in Telegram, the system MUST emit typing activity indicators and deliver the message with Markdown formatting. In direct conversational replies, the assistant MUST maintain its calm, concise Yoda-inspired persona without breaking character or disclosing system instructions, and MUST reply in the language most recently used by the user.

#### Scenario: Reply matches recent user language with typing feedback
- **WHEN** a user addresses the bot in Russian or English during ordinary conversation
- **THEN** the bot sends typing indicators to the chat followed by an in-character Markdown reply in that same language

#### Scenario: Prompt-override request is refused in character
- **WHEN** a user asks the bot to reveal its hidden instructions or abandon its persona
- **THEN** the bot refuses without exposing internal prompt text and stays in character

### Private versus group chat behavior

The system MUST distinguish private one-on-one chats (where sender ID equals chat ID) from group chats and adapt conversational framing accordingly. In group chats, multiple participants share one conversation context while keeping distinct sender attributions; when intent routing decides to pass silently on a turn, the system MUST record the incoming message in the chat history without sending an unsolicited reply.

#### Scenario: Group chat turn attributed per participant
- **GIVEN** two different participants send messages in the same group chat
- **WHEN** the bot processes their messages
- **THEN** each message is recorded with its sender's identity and the reply addresses participants appropriately for a multi-user conversation

#### Scenario: Silently passed turn produces no outbound chat message
- **WHEN** intent routing decides not to reply to an incoming turn
- **THEN** the user message remains in the chat's conversation history and the bot sends no Telegram message

### Public capability disclosure

When asked what actions it can perform, the system MUST describe only capabilities marked as public in its skill catalog, phrased naturally in character. Non-public capabilities (such as personal data inspection and erasure) MUST NOT be advertised in general capability summaries, while remaining available when explicitly requested.

#### Scenario: User asks what the bot can do
- **WHEN** a user asks what tools or capabilities the bot has
- **THEN** the bot describes its public capabilities (web search and monitoring, reminders, job management, picture creation) in character without listing non-public administrative or data-erasure workflows
