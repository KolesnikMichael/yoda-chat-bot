---
title: "Scheduling, reminders, and job management"
updated: 2026-11-29
tags:
  - specs
  - scheduling
  - jobs
---

# Scheduling, reminders, and job management

## Purpose

Defines how the bot schedules one-time and recurring static reminders versus deferred dynamic tasks, enforces IANA timezone identity on local-time schedules, delivers scheduled runs at fire time, lets users inspect and cancel active jobs per chat, and reconciles stale job metadata.

## Guarantees

### Static reminders versus dynamic scheduled tasks

The system MUST distinguish two kinds of scheduled jobs, independent of whether the schedule is one-time or recurring:
1. **Static message reminders:** store fixed reminder text known at creation time. At creation, the bot MUST confirm only that stored text was scheduled (never implying live lookup at fire time); at fire time, the bot MUST deliver the stored reminder text without claiming fresh external recomputation. If a request requires fresh external data, web search, or monitoring at fire time (including a follow-up that only changes the time of a prior fresh-data request), static reminder scheduling MUST reject it rather than storing a misleading static reminder.
2. **Dynamic scheduled tasks:** schedule a capability (such as web search) to run fresh at trigger time with a self-contained task description and any active source-domain constraints. At creation, the bot MUST confirm only that future execution was scheduled and MUST NOT claim or predict future results; at fire time, the bot MUST execute the capability fresh and deliver its grounded outcome (or a safe transient failure notice if scheduled execution crashes).

Scheduling meta-capabilities themselves (creating a reminder inside a scheduled task) MUST be rejected.

#### Scenario: Static daily reminder delivers stored text without claiming live data
- **WHEN** a user schedules `"Every day at 9:00 remind me to take vitamins"`
- **THEN** creation confirms a stored recurring reminder, and each firing delivers that reminder without claiming a live external lookup occurred

#### Scenario: Recurring weather monitoring schedules a dynamic task
- **WHEN** a user asks `"Every morning at 8:00 send me today's forecast"`
- **THEN** the bot schedules a recurring dynamic search task (without fabricating tomorrow's weather at creation time) and runs a fresh search each morning when the job fires

#### Scenario: Crashed dynamic job notifies chat safely
- **GIVEN** a scheduled dynamic task triggers in a chat
- **WHEN** execution raises an unexpected runtime error
- **THEN** the chat receives a capability-agnostic transient failure notice without internal tracebacks or provider details

### Mutually exclusive timing modes and recurrence bounds

Every scheduled reminder or dynamic task MUST specify exactly one timing mode:
1. **Relative delay** (in minutes from now)
2. **Absolute local date and time** (year, month, day, hour, minute, plus valid IANA timezone)
3. **Recurring 5-field cron schedule** (plus valid IANA timezone)

One-time schedules resolving to the current instant or the past MUST be rejected. Recurring cron schedules firing more frequently than once every 5 minutes MUST be rejected.

#### Scenario: Past one-time timestamp is rejected
- **WHEN** a scheduling request resolves to a timestamp in the past
- **THEN** no job is registered in the scheduler and the bot does not claim the reminder was set

#### Scenario: Sub-5-minute recurring cron is rejected
- **WHEN** a recurring schedule requests execution every minute or every 2 minutes
- **THEN** scheduling rejects the cron interval and no job is created

### IANA timezone resolution for absolute and recurring schedules

Absolute and recurring local-time schedules MUST be persisted and registered with an explicit valid IANA timezone identifier (such as `Europe/Moscow` or `UTC`). Bare UTC offsets (such as `+03:00` or `UTC+3`) MUST NEVER be accepted as timezone identity or silently coerced to `UTC`. When scheduling local wall-clock times, the system MUST resolve timezone identity in strict order:
1. Valid IANA timezone explicitly stated in the current request
2. Valid IANA timezone already stored in the user's chat profile
3. Unambiguous named city or region in the request or profile — inferred to an IANA timezone, saved to the user's profile alongside location, and passed explicitly to the schedule
4. Single clarifying question asking the user for their city/region or IANA timezone name (never asking for their current wall clock)

Relative-delay schedules (`in 30 minutes`) MUST NOT ask for timezone clarification; display formatting uses a valid explicit or profile IANA timezone if available, otherwise `UTC`.

#### Scenario: Unambiguous city infers and persists IANA timezone
- **GIVEN** a user has no timezone stored in their profile and asks `"Remind me tomorrow at 15:00 in Berlin to call Anna"`
- **WHEN** the bot processes the request
- **THEN** `Europe/Berlin` and `"Berlin"` are saved to the user's profile and the reminder is scheduled for 15:00 `Europe/Berlin` without asking a clarifying question

#### Scenario: Bare UTC offset triggers city or IANA clarification
- **GIVEN** a user has no valid profile timezone and asks `"Remind me every day at 09:00 UTC+3"`
- **WHEN** the bot processes the request
- **THEN** the bot rejects `+03:00` as insufficient identity and asks once for a city/region or IANA timezone name

#### Scenario: Relative delay schedules immediately without timezone prompt
- **GIVEN** a user has no location or timezone in their profile
- **WHEN** the user asks `"Remind me in 20 minutes to check the oven"`
- **THEN** the one-time reminder is scheduled immediately without asking for a city or timezone

### Chat-scoped job inspection, cancellation, and reconciliation

Users MUST be able to list and cancel active scheduled jobs (both static reminders and dynamic tasks) belonging to the current chat. Job listings MUST show one-time jobs in the job's stored local time and recurring jobs with their recurrence schedule, without cluttering the user-facing reply with raw IANA timezone identifiers. When multiple active jobs match a user's cancellation description, the bot MUST ask the user to clarify which job to cancel; when asked to cancel all jobs in the chat, all active jobs in that chat MUST be cancelled. One-time job metadata MUST be removed automatically after firing; if a scheduled trigger fires for a job whose metadata was already removed, the orphan scheduler entry MUST be cancelled without sending a message. Stale job metadata entries with no live scheduler job MUST be cleaned up on startup and every 24 maintenance ticks.

#### Scenario: Ambiguous cancellation asks before removing jobs
- **GIVEN** a chat has two active reminders mentioning `"meeting"`
- **WHEN** the user asks `"Cancel my meeting reminder"`
- **THEN** the bot lists the matching options and asks which one to cancel before removing either job

#### Scenario: One-time reminder disappears from active jobs after firing
- **GIVEN** a one-time reminder is scheduled in a chat
- **WHEN** the reminder fires and delivers its message
- **THEN** a subsequent request to list active jobs in that chat no longer includes the fired reminder
