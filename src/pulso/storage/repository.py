"""Load database rows into the plain records the scoring core uses."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from pulso.models import ROLES, Account, Activity, Answer, Dataset, FeeChange, Person
from pulso.periods import Cycle
from pulso.storage.tables import (
    ActivityRow,
    PersonRow,
    ProjectRow,
    SurveyRequestRow,
    SurveyResponseRow,
)

SENT_STATUSES = ("sent", "answered")


def load_people(session: Session) -> tuple[Person, ...]:
    people = []
    query = select(PersonRow).where(PersonRow.active.is_(True)).order_by(PersonRow.id)
    for row in session.scalars(query):
        if row.role not in ROLES:
            raise ValueError(f"person {row.id} has an unknown role {row.role!r}")
        people.append(Person(row.id, row.name, row.role))
    return tuple(people)


def load_accounts(session: Session) -> tuple[Account, ...]:
    query = (
        select(ProjectRow)
        .options(selectinload(ProjectRow.client), selectinload(ProjectRow.fee_changes))
        .order_by(ProjectRow.id)
    )
    return tuple(
        Account(
            id=project.id,
            name=project.name,
            client=project.client.name,
            account_manager_id=project.account_manager_id,
            social_media_id=project.social_media_id,
            monthly_fee_cents=project.monthly_fee_cents,
            started_on=project.started_on,
            ended_on=project.ended_on,
            fee_changes=tuple(
                FeeChange(change.effective_on, change.monthly_fee_cents)
                for change in project.fee_changes
            ),
        )
        for project in session.scalars(query)
    )


def load_answers(session: Session) -> tuple[Answer, ...]:
    query = (
        select(SurveyResponseRow, SurveyRequestRow)
        .join(SurveyRequestRow, SurveyResponseRow.request_id == SurveyRequestRow.id)
        .order_by(SurveyResponseRow.id)
    )
    return tuple(
        Answer(
            account_id=request.project_id,
            cycle=Cycle.parse(request.cycle),
            nps=response.nps,
            csat=response.csat,
            manager_score=response.manager_score,
            social_media_score=response.social_media_score,
        )
        for response, request in session.execute(query)
    )


def load_activities(session: Session) -> tuple[Activity, ...]:
    return tuple(
        Activity(
            person_id=row.person_id,
            cycle=Cycle.parse(row.cycle),
            tasks_due=row.tasks_due,
            tasks_on_time=row.tasks_on_time,
            renewals_due=row.renewals_due,
            renewals_won=row.renewals_won,
            sales=row.sales,
        )
        for row in session.scalars(select(ActivityRow).order_by(ActivityRow.id))
    )


def count_sent(session: Session) -> dict[Cycle, int]:
    query = (
        select(SurveyRequestRow.cycle, func.count())
        .where(SurveyRequestRow.status.in_(SENT_STATUSES))
        .group_by(SurveyRequestRow.cycle)
    )
    return {Cycle.parse(cycle): int(total) for cycle, total in session.execute(query)}


def load_dataset(session: Session) -> Dataset:
    return Dataset(
        people=load_people(session),
        accounts=load_accounts(session),
        answers=load_answers(session),
        activities=load_activities(session),
        surveys_sent=count_sent(session),
    )
