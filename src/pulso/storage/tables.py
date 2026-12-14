"""Database tables (SQLAlchemy 2.0, typed). SQLite by default; any SQLAlchemy URL works."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)
from sqlalchemy.pool import StaticPool

IN_MEMORY_URLS = ("sqlite://", "sqlite:///:memory:")


class Base(DeclarativeBase):
    pass


class PersonRow(Base):
    __tablename__ = "people"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(default=True)


class ClientRow(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    whatsapp: Mapped[str | None] = mapped_column(String(20))
    whatsapp_group: Mapped[str | None] = mapped_column(String(64))


class ProjectRow(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    name: Mapped[str] = mapped_column(String(160))
    account_manager_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    social_media_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    monthly_fee_cents: Mapped[int]
    started_on: Mapped[date] = mapped_column(Date)
    ended_on: Mapped[date | None] = mapped_column(Date)

    client: Mapped[ClientRow] = relationship()
    fee_changes: Mapped[list[FeeChangeRow]] = relationship(order_by="FeeChangeRow.effective_on")


class FeeChangeRow(Base):
    __tablename__ = "fee_changes"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    effective_on: Mapped[date] = mapped_column(Date)
    monthly_fee_cents: Mapped[int]


class SurveyRequestRow(Base):
    """One survey per project and cycle; the unique constraint is the dispatch's duplicate lock."""

    __tablename__ = "survey_requests"
    __table_args__ = (UniqueConstraint("project_id", "cycle", name="uq_request_project_cycle"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    cycle: Mapped[str] = mapped_column(String(7))
    channel: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(12), default="pending")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    project: Mapped[ProjectRow] = relationship()
    response: Mapped[SurveyResponseRow | None] = relationship(back_populates="request")


class SurveyResponseRow(Base):
    """At most one answer per request, and each provider response is stored once."""

    __tablename__ = "survey_responses"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("survey_requests.id"), unique=True)
    external_id: Mapped[str] = mapped_column(String(64), unique=True)
    nps: Mapped[int]
    csat: Mapped[int]
    manager_score: Mapped[int]
    social_media_score: Mapped[int]
    feedback: Mapped[str | None] = mapped_column(Text)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    request: Mapped[SurveyRequestRow] = relationship(back_populates="response")


class ActivityRow(Base):
    """Monthly operational numbers per person, imported from the task and CRM tools."""

    __tablename__ = "activity"
    __table_args__ = (UniqueConstraint("person_id", "cycle", name="uq_activity_person_cycle"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    cycle: Mapped[str] = mapped_column(String(7))
    tasks_due: Mapped[int] = mapped_column(default=0)
    tasks_on_time: Mapped[int] = mapped_column(default=0)
    renewals_due: Mapped[int] = mapped_column(default=0)
    renewals_won: Mapped[int] = mapped_column(default=0)
    sales: Mapped[int] = mapped_column(default=0)


def make_engine(url: str) -> Engine:
    """SQLite gets foreign keys on, a folder for its file, and one shared connection in memory."""
    if not url.startswith("sqlite"):
        return create_engine(url)  # pragma: no cover - needs a server and its driver
    if url in IN_MEMORY_URLS:
        engine = create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    else:
        path = url.split(":///", 1)[-1]
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _foreign_keys(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_schema(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def reset_schema(engine: Engine) -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)
