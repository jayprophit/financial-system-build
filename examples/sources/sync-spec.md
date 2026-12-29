# Offline Notes Product Specification

This document describes the synchronisation requirements for the demo notes product.

## Requirements

The operating system must support encrypted cross-device synchronisation with offline access, automatic conflict resolution and user-controlled cloud storage.

The application must authenticate each user before granting access to local notes.

The sync engine must not lose a note edit made while the device is offline.

The storage layer shall encrypt every note at rest with a per-user key.

The user interface should display synchronisation status clearly to the user.

The application must expose an HTTP API for synchronisation clients; the API must be versioned.

## Features

- Priority notes with reminders
- Full-text search across all notes
- Offline-first editing on mobile devices
- Export of notes as Markdown

## Data model

| Entity | Field | Type | Notes |
| --- | --- | --- | --- |
| Note | id | uuid | primary key |
| Note | body | text | encrypted at rest |
| Device | device_id | uuid | registered per user |

## Constraints

- Constraint: the first release must run without any paid cloud services.
- Assumption: users have at most five devices each.

## Risks

- Risk: key loss would make encrypted notes unrecoverable.
- Open question: should conflict resolution favour the newest edit or the local device?

## Decisions

- Decision: use a local-first data store with an append-only change log.
