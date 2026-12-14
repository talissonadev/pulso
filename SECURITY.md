# Security

## Reporting a vulnerability

Please report privately through GitHub: **Security → Report a vulnerability** on this repository.
Do not open a public issue. You can expect a first answer within five business days.

## Supported versions

Only the latest release receives fixes.

## How Pulso protects data

- Survey links carry an HMAC-signed, expiring request id in the URL fragment; respondents cannot
  change who they rate ([ADR 0002](docs/decisions/0002-signed-survey-links.md)).
- Typeform webhooks are verified with the `Typeform-Signature` header and a constant-time
  comparison.
- Answers are stored once, enforced by unique constraints
  ([ADR 0005](docs/decisions/0005-idempotent-intake.md)).
- With `PULSO_ENV=production` the app refuses to start on the development secret, on a secret
  shorter than 32 characters, or without a webhook secret.
- Phone numbers are masked in every log and console line.
- Secrets come only from environment variables. `.env` is ignored by git; `.env.example` holds
  placeholders only.

## Operating it

Pulso stores names, phone numbers and survey answers, which are personal data under the LGPD and
the GDPR. Restrict access to the database, back it up encrypted, keep answers only as long as you
need them, and rotate `PULSO_SECRET` and the webhook secret between survey rounds if they leak.
