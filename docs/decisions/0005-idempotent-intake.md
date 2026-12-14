# 5. Idempotent intake

Status: accepted · 2026-12-13

## Context

Webhook providers retry deliveries when they do not get a quick success, and clients sometimes
answer the same survey twice. Without protection the same answer counts twice and someone's score
moves for no reason. The same is true on the way out: running a dispatch twice must not message a
client twice.

## Decision

- Each provider response is stored once: `survey_responses.external_id` is unique.
- Each survey takes one answer, the first: `survey_responses.request_id` is unique.
- Each project gets one survey per month: `(project_id, cycle)` is unique in `survey_requests`.
- The code checks first and reports `duplicate`, but the database constraints are what guarantee
  it. If two deliveries race, the loser's commit fails with an integrity error, which is reported as
  `duplicate` too.
- Dispatch commits each request as soon as its message is sent. A crash halfway through never leads
  to a second message, and a failed send stays pending for the next run.

## Consequences

- The webhook can be retried any number of times safely.
- A second answer is ignored rather than overwriting the first; changing an answer is an explicit
  operation, not a side effect.
