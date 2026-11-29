---
title: "Inference configuration, runtime lifecycle, and operations"
updated: 2026-11-29
tags:
  - specs
  - inference
  - operations
---

# Inference configuration, runtime lifecycle, and operations

## Purpose

Defines the operator-facing `settings.json` contract for model providers and profiles, fail-fast startup validation, CLI execution modes, startup recovery and graceful shutdown ordering, and network-isolated routing evaluation.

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

Neither the main bot process nor the live routing evaluation CLI MAY silently fall back to another profile, model, or backend when configuration is missing or invalid:
1. **Main bot process:** MUST validate `inference` and all five consumer `model` references **before** constructing any external model client, and MUST validate remaining required runtime settings (`mind.*` compression/maintenance/summary-store blocks, `tavily_api_key`, `cloudflare_account_id`, `cloudflare_api_token`, and `bot_token` in normal mode or `bot_test_token` in `--test` mode) **before** starting Telegram polling.
2. **Live routing evaluation CLI:** MUST validate `inference` and `agent.model` **before** constructing the chat model client, and MUST validate the evaluation corpus and any requested `--case` ID **before** issuing any live model call, without requiring Telegram tokens, external tool keys, or the other four consumer `model` settings.

Unknown backends, missing required fields, empty `providers`/`profiles`, unknown profile or provider IDs, `base_url` on a `"mistral"` provider, or a non-`"openrouter"` embeddings backend on bot startup MUST raise an immediate error naming the offending configuration key or ID.

#### Scenario: Unknown profile reference aborts startup before network calls
- **GIVEN** `mind.memory.summarizer.model` points to a profile ID absent from `inference.profiles`
- **WHEN** the bot process starts
- **THEN** startup aborts immediately with an error naming the unknown profile ID without falling back to `mind.perception.language.model` or starting Telegram polling

#### Scenario: Non-OpenRouter embeddings profile is rejected at startup
- **GIVEN** `mind.memory.summary_store.embeddings.model` references a profile backed by `"mistral"`
- **WHEN** the bot process starts
- **THEN** startup fails fast with a clear backend mismatch error before initializing clients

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
