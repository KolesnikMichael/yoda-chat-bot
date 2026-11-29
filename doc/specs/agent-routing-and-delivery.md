---
title: "Agent routing, two-phase execution, and grounded delivery"
updated: 2026-11-29
tags:
  - specs
  - agent
  - routing
  - delivery
---

# Agent routing, two-phase execution, and grounded delivery

## Purpose

Defines how incoming user turns are routed between pending clarification sessions, new tool-assisted tasks, ordinary chat, or silent pass, how the agent selects and executes capabilities across separate selection and execution phases, and how final replies stay strictly grounded in proven side effects without leaking internal errors.

## Guarantees

### Intent routing and clarification resume precedence

When a chat has a suspended clarification session awaiting an answer, the next user turn in that chat MUST automatically resume that session without running fresh intent classification. When no suspended session exists, the system MUST route the turn to tool-assisted task execution, ordinary conversational reply, or silent no-reply using the current user text together with recent visible dialogue turns only (excluding non-visible profile snapshots, summaries, and raw system payloads) so short follow-up refinements of prior requests still route to tool-assisted task execution. If intent classification fails or errors, the system MUST fall back safely to an ordinary conversational reply rather than dropping the user's message.

#### Scenario: Pending clarification session takes precedence over intent classification
- **GIVEN** the assistant previously asked a clarifying question to complete an active task in a chat
- **WHEN** the user sends a short reply such as a city name or confirmation
- **THEN** the suspended task resumes directly with the user's answer instead of treating the reply as unrelated small talk

#### Scenario: Short parameter refinement routes to tool-assisted execution
- **GIVEN** recent visible dialogue contains a prior tool-backed request (such as a scheduled forecast)
- **WHEN** the user sends a brief follow-up refining only the time or constraint (e.g. `"Too early, make it 9 AM"`)
- **THEN** intent routing sees the recent visible exchange and routes the turn to tool-assisted task execution

#### Scenario: Classifier failure degrades gracefully to conversational reply
- **WHEN** intent classification fails or returns unparseable output
- **THEN** the turn is handled as ordinary conversation and the user still receives a reply

### Two-phase capability selection and scoped execution

Every new tool-assisted task MUST run capability selection before tool execution:
1. **Selection phase:** evaluates all available capabilities (both public and non-public) without access to executable tools or stored per-capability profile preferences, either selecting one capability with a self-contained distilled task and optional source-domain constraints, or terminating immediately as unsupported without selecting a capability. Selection MUST NOT suspend to ask the user a question before choosing a capability.
2. **Execution phase:** activates only the selected capability's workflow, allowed tools, and durable profile preferences for that capability alone (never exposing preferences belonging to other capabilities).

Authoritative instructions, catalogs, workflows, and validation feedback MUST remain separated from untrusted user text and quoted dialogue so user input is never treated as system control instructions. Each phase permits at most one automatic corrective retry on malformed or invalid model decisions; a second invalid decision MUST terminate the run as a safe failure and clear any stored session for that chat.

#### Scenario: Selection chooses a non-public capability when requested
- **WHEN** a user asks to export or erase all stored personal data
- **THEN** capability selection can select the non-public personal-data workflow even though it is omitted from public chat capability summaries

#### Scenario: Repeated invalid agent output terminates cleanly after one retry
- **GIVEN** the agent model emits malformed or policy-violating structured decisions twice in the same phase
- **WHEN** the single corrective retry is exhausted
- **THEN** execution stops, any persisted session for that chat is removed, and the user receives a safe temporary-failure response

### Clarification suspend and resume lifecycle

During capability execution, when required user input is missing or ambiguous, the system MUST ask a focused clarifying question, persist the execution state (including active capability, accumulated evidence, retry counters, and source constraints), and deliver the question naturally in the user's language. If a resume attempt finds no valid persisted session, the system MUST return a safe ambiguity response asking the user to restate or clarify their request, and MUST NOT fabricate a completed answer.

#### Scenario: Missing required detail suspends execution and resumes on answer
- **WHEN** a user requests an action missing an essential detail (such as an ambiguous target job to cancel)
- **THEN** the bot asks a clarifying question without claiming the action already happened, and completes the action once the user replies

#### Scenario: Expired or missing session yields a safe clarification prompt
- **GIVEN** a resume path is triggered for a chat whose persisted session is absent
- **WHEN** the bot handles the resume
- **THEN** the bot asks the user to clarify or restate what they need rather than claiming requested work succeeded

### Evidence-gated completion and capability-agnostic safe failures

The system MUST authorize user-visible task completion strictly from verified tool execution evidence. If a capability run finishes in prose without relevant successful tool evidence, or attempts to finish after a failed terminal side effect without a subsequent successful retry, the system MUST convert the result into a safe temporary failure rather than reporting success. All user-visible task failures MUST use one of three capability-agnostic dispositions — asking the user to clarify or rephrase when input is ambiguous, suggesting a retry later on temporary or ungrounded execution failures, or stating a capability boundary when a request is unsupported — and MUST NEVER expose internal skill names, tool names, model identifiers, schema errors, phase names, or storage details in Telegram replies.

#### Scenario: Unproven prose completion is blocked
- **GIVEN** an activated capability run produces a final answer without any successful tool call backing that operation
- **WHEN** the outcome is prepared for delivery
- **THEN** the bot delivers a safe transient failure message instead of claiming the requested action succeeded

#### Scenario: Unsupported action states boundary without leaking internals
- **WHEN** a user asks for a tool action outside all supported capabilities (or an activated workflow hits an unsupported boundary)
- **THEN** the bot politely states that it cannot perform that request without mentioning internal skill, tool, schema, or provider names, and without inventing fake substitutes

### Claim-bounded companion delivery

When rendering any completed operation, clarification question, scheduled delivery, or safe failure into Yoda's conversational voice, the system MUST enforce explicit allowed and prohibited claim bounds: the reply MUST NOT invent facts absent from the verified outcome, alter certainty, claim a job was created when none was scheduled, or imply side effects that were not proven.

#### Scenario: Companion rephrases verified outcome in character without exaggerating facts
- **GIVEN** a capability run completes with verified tool evidence
- **WHEN** the companion renders the final Telegram reply
- **THEN** the message communicates the verified outcome in the user's recent language and Yoda's voice without adding unverified claims or unproven side effects
