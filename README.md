# Pulso

**Customer satisfaction that turns into team ranking.**

Pulso sends CSAT and NPS surveys over WhatsApp, ties every answer to the account manager and the
social media specialist who served that client, and turns it, together with productivity,
renewals, sales and revenue retention, into points for the month and for the year so far.

This is the open-source rebuild of a system I built for a real company, where it has been running
in production for over a year. Only the company's name is withheld; see [About](#about).

[![CI](https://github.com/talissonadev/pulso/actions/workflows/ci.yml/badge.svg)](https://github.com/talissonadev/pulso/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)
![Coverage 100%](https://img.shields.io/badge/coverage-100%25-3dd68c)
[![License: MIT](https://img.shields.io/badge/license-MIT-f2c45c)](LICENSE)

[Leia em português](README.pt-BR.md) · [Live demo](https://talissonadev.github.io/pulso/) (fictional data)

![Pulso dashboard: company KPIs, monthly podium and points per metric](docs/img/dashboard.png)

## Why

Satisfaction surveys usually end up in a spreadsheet nobody links to the people who did the work.
Team rankings get rebuilt by hand every month, and year-to-date numbers are often wrong because
monthly percentages get averaged. Pulso closes the loop:

- **One survey per active project and month**, sent to the client's WhatsApp group or private chat.
- **Attribution on the server.** The link carries a signed survey id, so a respondent cannot change
  who is being rated.
- **The same math every month**, from scoring rules you edit as data, not code.
- **Two rankings**: the month, and the year so far.

## How it works

```mermaid
flowchart LR
    P[(Projects, clients<br/>and people)] --> D[pulso dispatch]
    D -- "signed link" --> W[WhatsApp<br/>Evolution API · Cloud API]
    W --> C((Client))
    C --> F[Typeform]
    F -- "webhook + HMAC" --> A[FastAPI<br/>/webhooks/typeform]
    A --> DB[(SQLite / Postgres)]
    DB --> K[KPIs<br/>month · year to date]
    R[rules/default.toml] --> S[scoring]
    K --> S --> RK[rankings]
    RK --> UI[dashboard]
    RK --> J[snapshot JSON]
```

More detail in [docs/architecture.md](docs/architecture.md).

## Quickstart

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pulso demo     # sample data for Cidadela, a fictional agency, plus the dashboard data
uv run pulso serve    # API and dashboard on http://127.0.0.1:8000
```

Or open `dashboard/index.html` straight from disk: the data also ships as a script.

| Command | What it does |
|---|---|
| `pulso dispatch 2026-11 --dry-run` | previews November's survey messages without sending |
| `pulso ranking 2026-11 --scope ytd --role social_media` | prints a ranking in the terminal |
| `pulso export 2026-11` | writes the dashboard data from the current database |
| `pulso seed --seed 8` | resets the database with another sample |

Configuration lives in environment variables; see [.env.example](.env.example).

## Scoring rules are data

```toml
[[roles.account_manager.metrics]]
key = "csat"
label = "CSAT"
min_samples = 3          # fewer answers than this and the metric does not count that month
bands = [
  { threshold = 90, points = 30 },
  { threshold = 80, points = 20 },
  { threshold = 70, points = 10 },
]
```

Edit [src/pulso/rules/default.toml](src/pulso/rules/default.toml) or point `PULSO_RULES` to your own
file. Rules are validated on load: unknown metrics, repeated thresholds and bands that pay more for
a worse result are rejected with a clear message.

| Metric | Definition |
|---|---|
| `csat` | share of answers that are 4 or 5 on a 1-5 scale |
| `nps` | % promoters (9-10) minus % detractors (0-6) |
| `person_score` | average rating of the account manager or the social media specialist (1-5) |
| `productivity` | tasks delivered on time / tasks due |
| `renewal_rate` | renewals won / renewals due |
| `sales` | sales closed (points per sale, capped) |
| `nrr` | recurring revenue at the end of the window from accounts active at its start / their revenue at the start |
| `logo_churn` | accounts lost / accounts active at the start |

Year-to-date values are pooled from raw answers, never averaged from monthly percentages, and
year-to-date points are the sum of monthly points, like a championship
([ADR 0004](docs/decisions/0004-year-to-date.md)).

## Security

- **Signed, expiring survey links.** HMAC-SHA256 over the survey id and an expiry, carried in the
  URL fragment, which browsers never send to servers or proxy logs.
- **Verified webhooks.** The `Typeform-Signature` header is checked with a constant-time comparison.
- **Idempotent intake.** Retried webhooks and a second answer to the same survey are ignored,
  enforced by unique constraints, not just by a check.
- **Fail closed in production.** With `PULSO_ENV=production` the app refuses to start on the
  default secret or without a webhook secret, and refuses to overwrite data with samples.
- **No phone numbers in logs.** Recipients are masked everywhere they are printed.
- **Sample data cannot reach anyone.** Its phone numbers use the area code 00, which does not exist.

Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## WhatsApp

| Adapter | Use it when |
|---|---|
| `console` (default) | developing: messages are printed, not sent |
| `evolution` | you run an [Evolution API](https://github.com/EvolutionAPI/evolution-api) gateway; reaches groups |
| `whatsapp_cloud` | you use the official WhatsApp Business Cloud API; approved template, private chats only |

Adding a provider means writing one class with a `send(message) -> str` method
([ADR 0003](docs/decisions/0003-messaging-port.md)).

## Project layout

```
src/pulso/
  periods.py        monthly cycles and year-to-date windows
  kpis.py           CSAT, NPS and percentage formulas
  models.py         plain records the core works on
  metrics.py        every scorable metric, per person and window
  scoring.py        rules as data, points and ranking
  ranking.py        month and year-to-date rankings
  surveys/          dispatch, signed links, webhook intake
  messaging/        WhatsApp adapters behind one port
  storage/          SQLAlchemy tables and loading
  api.py            FastAPI app
  report.py         dashboard snapshot
  seed.py           deterministic sample data
  cli.py            command line
dashboard/          static dashboard, no build step
docs/               architecture and decision records
```

## Development

```bash
uv run pytest          # 148 tests, 100% branch coverage, property-based tests with Hypothesis
uv run ruff check .    # lint, including security rules
uv run ruff format .   # format
uv run mypy            # strict type checking
```

CI runs all four on Python 3.12 to 3.15 for every push and pull request.

## Decisions

1. [Rules as data](docs/decisions/0001-rules-as-data.md)
2. [Signed survey links](docs/decisions/0002-signed-survey-links.md)
3. [Messaging behind a port](docs/decisions/0003-messaging-port.md)
4. [Year to date: pooled values, summed points](docs/decisions/0004-year-to-date.md)
5. [Idempotent intake](docs/decisions/0005-idempotent-intake.md)

## Limitations and roadmap

- An account keeps one account manager and one social media specialist for its whole history.
  Reassignments need an ownership history table.
- Form intake speaks Typeform's webhook format; other providers need a parser.
- Next: database migrations with Alembic, detractor alerts that open a task, imports from ClickUp
  and CRMs for the monthly activity numbers.

## About

*Pulso* is Portuguese for pulse: the system takes the pulse of every client, every month. It is the
name I gave to the satisfaction-and-ranking system I built for a B2B marketing and sales
accelerator, whose name stays confidential. There, ClickUp holds the projects and the people, Make
and n8n run the flows and Typeform collects the answers. It has been in production for over a year
and is still in use.

This repository rebuilds that system from scratch as open source. It holds none of the original
code or data: every name and number here belongs to **Cidadela**, a fictional company.

Made by [Talisson Augusto](https://outzo.com.br) · [LinkedIn](https://www.linkedin.com/in/talissonaugusto/)

## License

[MIT](LICENSE)
