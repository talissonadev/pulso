# Architecture

Pulso is a small, layered Python application. The scoring core is pure functions over plain
records, so every number on the dashboard can be reproduced in a unit test without a database.

```mermaid
flowchart TB
    subgraph edges[Edges]
        CLI[cli.py · Typer]
        API[api.py · FastAPI]
        UI[dashboard/ · static]
    end
    subgraph services[Services]
        DSP[surveys/dispatch.py]
        INT[surveys/intake.py]
        TOK[surveys/tokens.py]
        RNK[ranking.py]
        REP[report.py]
    end
    subgraph core[Core: pure, no I/O]
        MET[metrics.py]
        KPI[kpis.py]
        SCO[scoring.py]
        PER[periods.py]
        MOD[models.py]
    end
    subgraph adapters[Adapters]
        DB[storage/ · SQLAlchemy]
        MSG[messaging/ · WhatsApp]
    end
    CLI --> DSP & RNK & REP
    API --> INT & RNK & REP
    UI -. reads JSON .-> REP
    DSP --> TOK & MSG & DB
    INT --> TOK & DB
    RNK --> MET & SCO
    REP --> RNK
    MET --> KPI & MOD & PER
    DB -- load_dataset --> MOD
```

## A survey's life

```mermaid
sequenceDiagram
    autonumber
    participant Op as Operator
    participant P as Pulso
    participant W as WhatsApp
    participant C as Client
    participant T as Typeform
    Op->>P: pulso dispatch 2026-11
    P->>P: one request per active project (unique per project and month)
    P->>W: message with form_url#request=<signed id>
    W->>C: "How was November with us?"
    C->>T: answers (hidden field: request)
    T->>P: POST /webhooks/typeform + Typeform-Signature
    P->>P: verify HMAC, verify link, store once
    Op->>P: pulso export 2026-11
    P-->>Op: rankings and KPIs for the dashboard
```

## Data model

| Table | Holds | Notes |
|---|---|---|
| `people` | account managers and social media specialists | `role` decides which rules apply |
| `clients` | WhatsApp number and, optionally, a group id | groups win over private chats |
| `projects` | who manages and who serves each account, its fee, start and end | money in integer cents |
| `fee_changes` | price changes over time | feeds NRR |
| `survey_requests` | one per project and month | unique `(project_id, cycle)` is the dispatch lock |
| `survey_responses` | the answer | unique `request_id` and unique provider `external_id` |
| `activity` | monthly tasks, renewals and sales per person | imported from task and CRM tools |

## Where the numbers come from

- **Survey metrics** (`csat`, `nps`, `person_score`) use the answers to surveys about the cycle,
  whatever day they arrived.
- **Activity metrics** (`productivity`, `renewal_rate`, `sales`) use the imported monthly numbers.
- **Revenue metrics** (`nrr`, `logo_churn`) follow the accounts that were active when the window
  opened; accounts that start inside the window are new business and stay out.

## Extending

- **A new metric**: compute it in `metrics.person_metrics`, add its key to `METRICS`, then score it
  in the TOML file.
- **A new WhatsApp provider**: one class with `send(message) -> str`, registered in
  `messaging.build_messenger`.
- **Another form provider**: a parser that returns `FormAnswer`; storage and attribution stay the
  same.
- **Postgres**: set `PULSO_DATABASE_URL` and install the driver. Use migrations (Alembic) before
  changing tables in production.
