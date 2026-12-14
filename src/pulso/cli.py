"""Command line: pulso demo | seed | dispatch | ranking | export | serve | init."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer
from sqlalchemy.orm import Session

from pulso import __version__
from pulso.config import Settings
from pulso.messaging import build_messenger, mask
from pulso.models import Role
from pulso.periods import Cycle
from pulso.ranking import Scope
from pulso.ranking import ranking as build_ranking
from pulso.report import build_snapshot, write_snapshot
from pulso.scoring import Rules
from pulso.seed import COMPANY
from pulso.seed import seed as seed_database
from pulso.storage.repository import load_dataset
from pulso.storage.tables import create_schema, make_engine, reset_schema, session_factory
from pulso.surveys.dispatch import dispatch as dispatch_surveys

app = typer.Typer(
    help="Pulso: customer satisfaction that turns into team ranking.",
    no_args_is_help=True,
    add_completion=False,
)

DEFAULT_SNAPSHOT = Path("dashboard/data/pulso.json")
DEMO_UNTIL = Cycle(2026, 11)


class ScopeOption(StrEnum):
    month = "month"
    ytd = "ytd"


class TeamOption(StrEnum):
    account_manager = "account_manager"
    social_media = "social_media"


def _settings() -> Settings:
    settings = Settings.from_env()
    settings.validate()
    return settings


@contextmanager
def _database(settings: Settings, *, reset: bool = False) -> Iterator[Session]:
    """A session on the configured database; ``reset`` drops everything first."""
    engine = make_engine(settings.database_url)
    try:
        if reset:
            reset_schema(engine)
        else:
            create_schema(engine)
        with session_factory(engine)() as session:
            yield session
    finally:
        engine.dispose()


def _cycle(text: str) -> Cycle:
    try:
        return Cycle.parse(text)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


def _refuse_in_production(settings: Settings) -> None:
    if settings.env == "production":
        typer.echo("Refusing to replace data with samples when PULSO_ENV=production.", err=True)
        raise typer.Exit(code=1)


@app.command()
def version() -> None:
    """Print the version."""
    typer.echo(__version__)


@app.command()
def init() -> None:
    """Create the database tables."""
    settings = _settings()
    with _database(settings):
        pass
    typer.echo(f"Database ready: {settings.database_url}")


@app.command()
def seed(
    year: Annotated[int, typer.Option(help="Year of the sample data.")] = 2026,
    months: Annotated[int, typer.Option(help="Months of the year to generate.")] = 11,
    seed: Annotated[int, typer.Option(help="Random seed; same seed, same data.")] = 7,
) -> None:
    """Reset the database and fill it with sample data for Cidadela (fictional)."""
    settings = _settings()
    _refuse_in_production(settings)
    with _database(settings, reset=True) as session:
        summary = seed_database(session, year=year, months=months, seed=seed)
    typer.echo(
        f"{COMPANY} (fictional): {summary.people} people, {summary.projects} projects, "
        f"{summary.requests} surveys sent, {summary.responses} answered."
    )


@app.command()
def demo(
    out: Annotated[
        Path, typer.Option(help="Where to write the dashboard data.")
    ] = DEFAULT_SNAPSHOT,
) -> None:
    """Sample data and dashboard export in one step."""
    settings = _settings()
    _refuse_in_production(settings)
    with _database(settings, reset=True) as session:
        summary = seed_database(session, year=DEMO_UNTIL.year, months=DEMO_UNTIL.month)
        dataset = load_dataset(session)
    rules = Rules.load(settings.rules_path)
    snapshot = build_snapshot(dataset, rules, DEMO_UNTIL, company=COMPANY)
    json_path, script_path = write_snapshot(snapshot, out)
    typer.echo(
        f"{COMPANY} (fictional): {summary.responses} answers from {summary.projects} projects.\n"
        f"Dashboard data: {json_path} and {script_path}\n"
        "Open dashboard/index.html, or run: pulso serve"
    )


@app.command()
def dispatch(
    cycle: Annotated[str, typer.Argument(help="Month the survey asks about, YYYY-MM.")],
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without sending.")] = False,
) -> None:
    """Send this month's surveys over the configured messenger."""
    settings = _settings()
    target = _cycle(cycle)
    with _database(settings) as session:
        report = dispatch_surveys(
            session,
            target,
            build_messenger(settings),
            secret=settings.secret,
            form_url=settings.form_url,
            dry_run=dry_run,
        )
    for message in report.previews:
        typer.echo(f"-> {mask(message.recipient)}  {message.text}")
    summary = (
        f"{target}: {report.sent} sent, {report.already_sent} already sent, "
        f"{report.no_contact} without contact, {report.failed} failed"
    )
    if dry_run:
        summary += f", {len(report.previews)} previewed (nothing sent)"
    typer.echo(summary)
    if report.failed:
        raise typer.Exit(code=1)


@app.command()
def ranking(
    cycle: Annotated[str, typer.Argument(help="Month, YYYY-MM.")],
    scope: Annotated[ScopeOption, typer.Option(help="month or ytd.")] = ScopeOption.month,
    role: Annotated[TeamOption, typer.Option(help="Which team.")] = TeamOption.account_manager,
) -> None:
    """Print a ranking."""
    settings = _settings()
    target = _cycle(cycle)
    with _database(settings) as session:
        dataset = load_dataset(session)
    team: Role = "account_manager" if role is TeamOption.account_manager else "social_media"
    period: Scope = "month" if scope is ScopeOption.month else "ytd"
    entries = build_ranking(dataset, Rules.load(settings.rules_path), target, team, period)
    if not entries:
        typer.echo("No one to rank yet. Try: pulso demo")
        return
    for entry in entries:
        person = entry.score
        details = ", ".join(f"{metric.label} {metric.points}" for metric in person.metrics)
        points = f"{person.points:>4}/{person.max_points:<4}"
        typer.echo(f"{entry.rank:>3}  {person.name:<14} {points}  {details}")


@app.command()
def export(
    until: Annotated[str, typer.Argument(help="Last month to include, YYYY-MM.")],
    out: Annotated[Path, typer.Option(help="Where to write the data.")] = DEFAULT_SNAPSHOT,
) -> None:
    """Write the dashboard data from the current database."""
    settings = _settings()
    target = _cycle(until)
    with _database(settings) as session:
        dataset = load_dataset(session)
    snapshot = build_snapshot(dataset, Rules.load(settings.rules_path), target)
    json_path, script_path = write_snapshot(snapshot, out)
    typer.echo(f"Wrote {json_path} and {script_path}")


@app.command()
def serve(
    host: Annotated[str, typer.Option(help="Interface to bind.")] = "127.0.0.1",
    port: Annotated[int, typer.Option(help="Port.")] = 8000,
    dashboard: Annotated[Path, typer.Option(help="Static dashboard folder.")] = Path("dashboard"),
) -> None:  # pragma: no cover - starts a server
    """Run the API and the dashboard."""
    import uvicorn

    from pulso.api import create_app

    uvicorn.run(create_app(_settings(), dashboard=dashboard), host=host, port=port)
