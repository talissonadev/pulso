"""HTTP API: the Typeform webhook, rankings and the dashboard snapshot."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from pulso import __version__
from pulso.config import Settings
from pulso.models import Role
from pulso.periods import Cycle
from pulso.ranking import Scope, ranking
from pulso.report import build_snapshot, entry_to_dict
from pulso.scoring import Rules
from pulso.storage.repository import load_dataset
from pulso.storage.tables import create_schema, make_engine, session_factory
from pulso.surveys.intake import (
    PayloadError,
    UnknownRequestError,
    parse_typeform,
    store_answer,
    verify_signature,
)
from pulso.surveys.tokens import ExpiredTokenError, InvalidTokenError


def get_session(request: Request) -> Iterator[Session]:
    factory: sessionmaker[Session] = request.app.state.sessions
    with factory() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def _cycle(text: str) -> Cycle:
    try:
        return Cycle.parse(text)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def create_app(
    settings: Settings | None = None,
    *,
    engine: Engine | None = None,
    dashboard: Path | None = None,
) -> FastAPI:
    """Build the app. Production settings are validated before anything else happens."""
    settings = settings or Settings.from_env()
    settings.validate()
    engine = engine or make_engine(settings.database_url)
    create_schema(engine)
    rules = Rules.load(settings.rules_path)

    app = FastAPI(
        title="Pulso",
        version=__version__,
        summary="Customer satisfaction that turns into team ranking.",
    )
    app.state.sessions = session_factory(engine)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.post("/webhooks/typeform")
    async def typeform_webhook(request: Request, session: SessionDep) -> dict[str, str]:
        raw = await request.body()
        signature = request.headers.get("Typeform-Signature")
        if settings.typeform_secret and not verify_signature(
            raw, signature, settings.typeform_secret
        ):
            raise HTTPException(status_code=401, detail="invalid signature")
        try:
            payload: object = json.loads(raw)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="body is not valid JSON") from exc
        try:
            answer = parse_typeform(payload)
        except PayloadError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        try:
            outcome = await run_in_threadpool(store_answer, session, answer, settings.secret)
        except ExpiredTokenError as exc:
            raise HTTPException(status_code=410, detail="survey link expired") from exc
        except InvalidTokenError as exc:
            raise HTTPException(status_code=403, detail="invalid survey link") from exc
        except UnknownRequestError as exc:
            raise HTTPException(status_code=404, detail="survey not found") from exc
        return {"status": outcome}

    @app.get("/rankings/{cycle}")
    def get_ranking(
        cycle: str,
        session: SessionDep,
        scope: Scope = "month",
        role: Role = "account_manager",
    ) -> list[dict[str, Any]]:
        entries = ranking(load_dataset(session), rules, _cycle(cycle), role, scope)
        return [entry_to_dict(entry) for entry in entries]

    @app.get("/snapshot/{until}")
    def snapshot(until: str, session: SessionDep) -> dict[str, Any]:
        return build_snapshot(load_dataset(session), rules, _cycle(until))

    if dashboard is not None and dashboard.is_dir():
        app.mount("/", StaticFiles(directory=dashboard, html=True), name="dashboard")
    return app
