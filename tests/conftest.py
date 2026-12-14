from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from pulso.scoring import Rules
from pulso.storage.tables import (
    ClientRow,
    PersonRow,
    ProjectRow,
    create_schema,
    make_engine,
    session_factory,
)


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = make_engine("sqlite://")
    create_schema(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with session_factory(engine)() as session:
        yield session


@pytest.fixture(scope="session")
def rules() -> Rules:
    return Rules.load()


@pytest.fixture
def agency(session: Session) -> dict[str, int]:
    """Two people and four projects: reached in a group, in private, not at all, and one ended."""
    manager = PersonRow(name="Ana R.", role="account_manager")
    social = PersonRow(name="Bruno M.", role="social_media")
    session.add_all([manager, social])
    session.flush()

    def project(client: ClientRow, *, started: date, ended: date | None = None) -> ProjectRow:
        return ProjectRow(
            client=client,
            name=client.name,
            account_manager_id=manager.id,
            social_media_id=social.id,
            monthly_fee_cents=300_000,
            started_on=started,
            ended_on=ended,
        )

    group = project(
        ClientRow(
            name="Padaria Grão", whatsapp="+5500900000001", whatsapp_group="120363000000000001@g.us"
        ),
        started=date(2026, 1, 1),
    )
    private = project(
        ClientRow(name="Ótica Olhar", whatsapp="+5500900000002"), started=date(2026, 1, 1)
    )
    silent = project(ClientRow(name="Sem Contato"), started=date(2026, 1, 1))
    ended = project(
        ClientRow(name="Encerrado", whatsapp="+5500900000003"),
        started=date(2025, 6, 1),
        ended=date(2026, 10, 15),
    )
    session.add_all([group, private, silent, ended])
    session.commit()
    return {
        "manager": manager.id,
        "social": social.id,
        "group_project": group.id,
        "private_project": private.id,
        "no_contact_project": silent.id,
        "ended_project": ended.id,
    }
