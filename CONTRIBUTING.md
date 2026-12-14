# Contributing

Thanks for taking the time. Issues and pull requests are welcome.

## Set up

```bash
uv sync
uv run pulso demo
```

## Before opening a pull request

```bash
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest
```

All four run in CI. Coverage must stay at or above 90%; new behavior comes with tests.

## Guidelines

- Keep the core (`kpis.py`, `metrics.py`, `scoring.py`, `periods.py`) free of I/O.
- New scoring behavior belongs in the rules file when it can; code changes should add new kinds
  of rules, not new numbers.
- Never commit real client data, phone numbers, tokens or `.env` files. Use the sample data.
- Write commit messages in the imperative ("Add detractor alert"), one change per commit.
- Record decisions that are hard to reverse in `docs/decisions/`.
