## Why

The App Key chat stream can stop before `message_end` when a usage event omits timing fields. The client also drops unrecognized events and tries to parse `[DONE]` as JSON.

## What changes

- Decode sparse usage and long-term memory events.
- Preserve chat event data and expose stream status and token totals.
- Use the same event and termination rules for new, repeated, and continued chat in both client modes.

## Scope

`hiagent-api` App Key chat SSE only. Blocking chat, workflow streams, and shared HTTP transport keep their current behavior.
