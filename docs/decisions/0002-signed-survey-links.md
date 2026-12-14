# 2. Signed survey links

Status: accepted · 2026-12-13

## Context

The survey form must know which project, account manager and social media specialist an answer
is about. Putting names or ids in plain URL parameters lets anyone edit them, and leaks them into
browser history, analytics and proxy logs.

## Decision

Each survey request gets a token: the request id and an expiry, signed with HMAC-SHA256 using
`PULSO_SECRET`. The link is `form_url#request=<token>`. Typeform reads hidden fields from the URL
fragment, and browsers never send fragments to servers.

When the answer comes back, Pulso verifies the signature and the expiry, then looks up the request
and its project. The people being rated are decided on the server, never by the form.

Links expire after 45 days, long enough for late answers, short enough that an old link stops
working.

## Consequences

- Respondents cannot change who they rate or which month they rate.
- The link carries no personal data.
- Rotating `PULSO_SECRET` invalidates every open link; do it between survey rounds.
- Production refuses to start with the development secret or one shorter than 32 characters.
