# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-13

### Added

- Survey dispatch over WhatsApp, one request per active project and month, with console,
  Evolution API and WhatsApp Cloud API adapters.
- Signed, expiring survey links carried in the URL fragment.
- Typeform webhook intake with signature verification, server-side attribution and idempotency.
- Metrics: CSAT, NPS, person rating, productivity, renewal rate, sales, NRR and logo churn.
- Scoring rules as data (TOML) with validation, monthly and year-to-date rankings.
- FastAPI app, command line, static dashboard and snapshot export.
- Deterministic sample data for Cidadela, a fictional company.
