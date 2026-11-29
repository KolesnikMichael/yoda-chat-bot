---
title: "Public agent capabilities: web search and picture creation"
updated: 2026-11-29
tags:
  - specs
  - agent
  - skills
---

# Public agent capabilities: web search and picture creation

## Purpose

Defines the externally observable behavior of the bot's public information-retrieval and media-generation capabilities — immediate and scheduled web search with domain constraints and source preferences, URL content extraction, and verified image generation and delivery. (Scheduling/job capabilities are specified in [[specs/scheduling-and-jobs|scheduling-and-jobs]]; personal-data workflows in [[specs/privacy-and-user-data|privacy-and-user-data]].)

## Guarantees

### Immediate web search and URL content extraction

When a user asks for current, changing, or externally verifiable facts, the system MUST search the web in the language of the user's request, optionally extract fuller text from relevant result URLs (up to 20 URLs per extraction step) when search snippets are insufficient, and synthesize a grounded answer in the user's language.

#### Scenario: Current factual question is answered from live web search
- **WHEN** a user asks for up-to-date external information (such as current exchange rates, news, or weather)
- **THEN** the bot runs a web search, extracts page content if needed, and replies with findings grounded in the retrieved results

### Source-domain precedence and strict domain enforcement

When performing or scheduling web research, the system MUST apply source preferences in strict precedence order:
1. **Strict per-request domain constraints** (e.g. `"only on accuweather.com"`): mechanically enforced on every search query and URL extraction (allowing only exact matching hosts or subdomains under an allowed host, with normalized lowercase IDNA hostnames and `www` preserved as distinct), and carried into scheduled dynamic tasks. If strict domains return no usable results, the bot MUST report that limitation and ask whether to widen the search — it MUST NEVER silently drop or broaden the domain restriction.
2. **Soft per-request source preferences** (e.g. `"preferably Reuters"`): prioritized first when no strict constraint applies, with fallback to broader sources permitted if preferred sources yield nothing useful.
3. **Durable profile preferences** for web search: used as defaults when the current request specifies no conflicting constraint.
4. **Unrestricted search** when none of the above apply.

Invalid domain constraints (wildcards, credentials, unsupported schemes, raw IP literals) MUST be rejected before executing external search calls.

#### Scenario: Strict domain restriction prevents silent widening on empty results
- **GIVEN** a user asks to check a topic `"strictly on example.org only"` and `example.org` has no matching results
- **WHEN** the search completes
- **THEN** the bot does not query unrestricted domains, informs the user that nothing usable was found on `example.org`, and asks whether to broaden the search

#### Scenario: Strict domain constraint carries into a scheduled recurring search
- **WHEN** a user asks `"Every morning at 9:00 in Europe/Moscow send me the forecast using only accuweather.com"`
- **THEN** the scheduled recurring task persists the strict `accuweather.com` restriction and enforces it on each scheduled run

### One-off versus lasting source preferences

The system MUST treat a source mentioned for a single request as request-scoped only and MUST NOT overwrite or append to the user's durable profile preferences unless the user explicitly states a lasting preference (such as `"from now on use X"`).

#### Scenario: One-off source request leaves durable profile preferences unchanged
- **GIVEN** a user asks `"Check today's news on bbc.com"` without expressing a permanent preference
- **WHEN** the request finishes
- **THEN** `bbc.com` is used for that turn only and is not saved into the user's durable profile preferences

#### Scenario: Explicit lasting preference is saved for future searches
- **WHEN** a user states `"From now on, check weather forecasts on accuweather.com"`
- **THEN** the preference is appended to the user's durable web-search preferences for that chat and guides subsequent searches

### Picture creation, visual self-verification, and captionless delivery

When a user explicitly asks to draw, generate, or create a new image, the system MUST translate and normalize the visual description into a concise English image-generation prompt, inspect the generated image visually against the intended scene, and retry generation with an adjusted prompt if the image diverges significantly (up to at most three generation attempts per request). Once an acceptable image is produced, the system MUST send the image file directly to the Telegram chat **without a photo caption**, delete the temporary local image file, and send a short in-character text reply afterward. If the user's visual request is empty or hopelessly vague, the bot MUST ask one clarifying question before generating; if image generation fails, the bot MUST report a safe transient failure without offering text-art substitutes.

#### Scenario: Clear image request delivers captionless photo plus companion comment
- **WHEN** a user asks `"Draw a small green frog in a Jedi robe at sunset"`
- **THEN** the bot generates and visually checks the image, sends the photo to the chat with no caption, removes the temporary cached image file, and follows up with an in-character text comment

#### Scenario: Vague image prompt asks for clarification first
- **WHEN** a user asks `"Draw something"` with no subject, scene, or style
- **THEN** the bot asks once what should appear in the picture before generating an image
