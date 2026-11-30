---
title: "Inference configuration, runtime lifecycle, and operations"
updated: 2026-11-30
tags:
  - specs
  - inference
  - operations
---

# Inference configuration, runtime lifecycle, and operations

## Purpose

Defines the operator-facing `settings.json` contract for model providers and profiles, fail-fast startup validation, operator notification of critical provider HTTP errors, CLI execution modes, startup recovery and graceful shutdown ordering, and network-isolated routing evaluation.

## Guarantees

### Shared inference catalog and independent per-consumer profile selection

`settings.json` MUST define a top-level `inference` object containing two non-empty maps:
1. `inference.providers`: transport entries keyed by provider ID, each specifying `backend` (`"mistral"` or `"openrouter"`) and a non-empty `api_key`. `"openrouter"` entries MAY specify a non-empty `base_url` (defaulting to `https://openrouter.ai/api/v1` with trailing slashes stripped); `"mistral"` entries MUST NOT specify `base_url`.
2. `inference.profiles`: model entries keyed by profile ID, each specifying `provider` (referencing an entry in `inference.providers`) and a non-empty `model_name`.

Five model consumers MUST resolve their profiles independently via profile IDs in `settings.json`:
- `mind.perception.language.model` (conversational replies and intent classification)
- `agent.model` (capability selection and execution)
- `mind.memory.summarizer.model` (conversation compression and profile extraction)
- `mind.perception.vision.model` (photo description, adapting multimodal payload format to the resolved provider's `backend`)
- `mind.memory.summary_store.embeddings.model` (summary vectorization, which MUST resolve to an `"openrouter"` provider)

Changing a consumer's `model` value to another valid profile ID in `settings.json` MUST retarget that consumer on restart without code changes and without affecting other consumers.

#### Scenario: Retargeting agent model leaves chat and summarizer unchanged
- **GIVEN** `inference.profiles` defines both an OpenRouter profile and a Mistral profile
- **WHEN** an operator changes only `agent.model` to the Mistral profile ID and restarts the bot
- **THEN** agent selection and execution use the Mistral profile while chat replies and compression continue using their configured OpenRouter profiles

### Fail-fast startup configuration validation

Neither the main bot process nor the live routing evaluation CLI MAY silently fall back to another profile, model, or backend, or silently disable operator notifications, when configuration is missing or invalid:
1. **Main bot process:** MUST validate `inference` and all five consumer `model` references **before** constructing any external model client, and MUST validate remaining required runtime settings (`care.admin_chat_id`, optional `care.cooldown_seconds`, `mind.*` compression/maintenance/summary-store blocks, `tavily_api_key`, `cloudflare_account_id`, `cloudflare_api_token`, and `bot_token` in normal mode or `bot_test_token` in `--test` mode) **before** starting Telegram polling. `care.admin_chat_id` MUST accept a non-zero integer or numeric integer string (normalized to an integer), and `care.cooldown_seconds` MUST default to `3600` seconds when omitted.
2. **Live routing evaluation CLI:** MUST validate `inference` and `agent.model` **before** constructing the chat model client, and MUST validate the evaluation corpus and any requested `--case` ID **before** issuing any live model call, without requiring `care` settings, Telegram tokens, external tool keys, or the other four consumer `model` settings.

Unknown backends, missing required fields, empty `providers`/`profiles`, unknown profile or provider IDs, `base_url` on a `"mistral"` provider, a non-`"openrouter"` embeddings backend, missing or non-object `care`, missing/blank/boolean/non-numeric/zero `care.admin_chat_id`, or boolean/non-integer/non-positive `care.cooldown_seconds` on bot startup MUST raise an immediate error naming the offending configuration key or ID.

#### Scenario: Unknown profile reference aborts startup before network calls
- **GIVEN** `mind.memory.summarizer.model` points to a profile ID absent from `inference.profiles`
- **WHEN** the bot process starts
- **THEN** startup aborts immediately with an error naming the unknown profile ID without falling back to `mind.perception.language.model` or starting Telegram polling

#### Scenario: Non-OpenRouter embeddings profile is rejected at startup
- **GIVEN** `mind.memory.summary_store.embeddings.model` references a profile backed by `"mistral"`
- **WHEN** the bot process starts
- **THEN** startup fails fast with a clear backend mismatch error before initializing clients

#### Scenario: Missing or invalid operator notification settings abort bot startup
- **GIVEN** `settings.json` omits `care.admin_chat_id`, sets a non-numeric or boolean `care.admin_chat_id`, or sets `care.cooldown_seconds` to `0` or a boolean
- **WHEN** the main bot process starts in default or `--test` mode
- **THEN** startup aborts immediately with an error naming the offending `care` setting before starting Telegram polling

### CLI modes, startup recovery, and graceful shutdown ordering

The bot CLI MUST support `-t` / `--test` (connect using `embodiment.telegram.bot_test_token` and log `INFO` to standard error on the console), `-d` / `--debug` (enable `DEBUG` logging to standard error on the console and, for `"mistral"`-backed chat consumers, write model exchange traces under `logs/`), and default production mode (connect using `embodiment.telegram.bot_token` and log `INFO` to `/var/log/yodabot/yodabot.log`).

On startup, before accepting steady-state background ticks, the system MUST restore and delete any saved Redis conversation stash, start the job scheduler, run an initial maintenance pass (removing stale job metadata and incomplete/orphaned vector summary records), and start the periodic maintenance loop (`mind.maintenance.tick_minutes`).

On graceful stop, the system MUST execute shutdown steps in order — stop the periodic maintenance loop, flush any pending debounced Telegram message batches, shut down the job scheduler, and save the active conversation stash to Redis — isolating errors per step so a failure in batch flushing or scheduler shutdown still attempts to save the conversation stash.

#### Scenario: Startup cleans stale metadata and starts periodic maintenance
- **GIVEN** Redis contains a graceful-shutdown conversation stash and stale job metadata with no live scheduler job
- **WHEN** the bot completes startup initialization
- **THEN** conversations are restored into memory, the Redis stash key is deleted, stale job metadata and incomplete vector summary records are removed, and the periodic maintenance loop is running

#### Scenario: Graceful stop flushes pending turns before saving conversation stash
- **GIVEN** active conversations and a buffered incoming message batch exist when the bot receives a stop signal
- **WHEN** graceful shutdown runs
- **THEN** the maintenance loop stops, the pending message batch is processed, the scheduler shuts down, and the updated conversations are written to the Redis conversation stash

### Network-isolated live routing evaluation CLI

Operators MUST be able to run the on-demand live routing evaluation CLI (`--case`, `--corpus`, `--report-dir`, `--settings`) against the synthetic evaluation corpus using `agent.model` resolved from `settings.json`. Passing an unknown `--case` ID or invalid inference configuration MUST fail before any live model call is made. During a live evaluation run, only the resolved chat model backend MAY make network calls — any attempted call to Telegram, web search, media generation, Redis, the job scheduler, or the vector store MUST fail immediately. Completed runs MUST write a JSON report under the configured report directory (`artifacts/live_routing_eval/` by default) recording model ID, prompt hashes, corpus version, stage pass metrics, and explicit exclusions without counting excluded or incomplete cases as passes.

#### Scenario: Unknown evaluation case fails before calling the live model
- **WHEN** an operator invokes the live routing evaluation CLI with `--case nonexistent-case-id`
- **THEN** the command exits with an error before issuing any live model request

#### Scenario: Live evaluation writes report while blocking external side effects
- **GIVEN** valid `inference` and `agent.model` settings in `settings.json`
- **WHEN** an operator runs the live routing evaluation CLI on an eligible corpus case
- **THEN** tool outputs are supplied from recorded corpus fixtures without external side effects, and a JSON evaluation report is written to the report directory

### Critical provider HTTP error notifications to operator

When any external HTTP service called by the running bot — conversational/vision/summarizer model inference, summary embeddings, web search or URL extraction, image generation, or speech recognition — responds with a critical client, credential, configuration, or quota HTTP status code (`400`, `401`, `402`, `403`, `404`, `410`, `422`, `432`, or `433`), the system MUST send a concise English plain-text Telegram alert directly to `care.admin_chat_id` without typing-indicator delays or Markdown formatting.

Each operator alert MUST report only the HTTP status code, the external provider identifier (the `inference.providers` entry ID for catalog-backed model and embeddings requests, or the external service identifier for web search/extraction, image generation, and speech recognition), and a non-sensitive target locator (the configured model name or operation identifier). Operator alerts MUST NOT contain credentials, raw HTTP response bodies, user identifiers, user chat identifiers, prompts, search queries, or user message text.

Repeated critical HTTP errors sharing the same `(provider, locator, status_code)` tuple MUST be suppressed in process memory for `care.cooldown_seconds` (default `3600` seconds) after an alert is emitted. Deduplication state MUST reside strictly in process memory (resetting on restart, with nothing written to Redis or the vector store), and an active cooldown on one `(provider, locator, status_code)` tuple MUST NOT suppress alerts when any of the provider, locator, or critical status code differs.

Non-critical HTTP statuses (including `200` responses carrying application-level error payloads, `429`, and `5xx`), network timeouts, connection errors, and local media decoding failures MUST NOT trigger operator alerts. Any failure while delivering an operator alert MUST be logged at warning level and isolated so it never aborts or alters a user turn, scheduled job, or background maintenance pass, while user-facing chat replies remain capability-agnostic without exposing HTTP status codes, provider names, or internal error details. Live routing evaluation CLI runs MUST NOT emit operator alerts.

#### Scenario: Critical HTTP status sends one plain-text privacy-safe alert and suppresses duplicates during cooldown
- **GIVEN** `care.admin_chat_id` and `care.cooldown_seconds` are configured in `settings.json`
- **WHEN** an external provider returns HTTP `401`, `402`, or `432` twice for the same provider and model/operation locator within `care.cooldown_seconds` during user turns or background maintenance
- **THEN** exactly one plain-text Telegram message containing the status code, provider identifier, and locator (and no credentials, response body, or user/chat data) is sent directly to `care.admin_chat_id`, and a subsequent identical failure after `care.cooldown_seconds` elapses sends a new alert

#### Scenario: Distinct locator or status code alerts independently during active cooldown
- **GIVEN** an alert was just sent for a critical HTTP status on one `(provider, locator, status_code)` tuple
- **WHEN** another critical HTTP error occurs within `care.cooldown_seconds` with a different status code, a different operation/model locator, or a different provider
- **THEN** the second critical HTTP error is not suppressed and sends its own plain-text alert to `care.admin_chat_id`

#### Scenario: Non-critical status or failed alert delivery preserves caller and user-chat behavior
- **GIVEN** an external service returns HTTP `429` or `500`, returns HTTP `200` with an application error payload, or returns HTTP `401` while Telegram alert delivery to `care.admin_chat_id` fails
- **WHEN** the bot handles the user turn, scheduled job, or maintenance pass
- **THEN** `429`, `500`, and `200` errors send no operator alert, a failed `401` alert is logged as a warning without crashing the caller, and any user-facing reply remains capability-agnostic without revealing status codes or provider names
