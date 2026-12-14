"""One survey request per active project and cycle, sent over WhatsApp.

Running a dispatch twice never messages a client twice: requests are unique per project and
cycle, and each is committed as soon as its message goes out. A failed send stays pending, so
the next run retries it.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from pulso.messaging.base import MessagingError, Messenger, SurveyMessage, mask
from pulso.periods import Cycle
from pulso.storage.tables import ProjectRow, SurveyRequestRow
from pulso.surveys.tokens import sign

logger = logging.getLogger(__name__)

DONE = ("sent", "answered")


def survey_link(form_url: str, token: str) -> str:
    """The token rides in the URL fragment, which browsers never send to servers or logs."""
    return f"{form_url}#request={token}"


@dataclass
class DispatchReport:
    cycle: Cycle
    sent: int = 0
    already_sent: int = 0
    no_contact: int = 0
    failed: int = 0
    previews: list[SurveyMessage] = field(default_factory=list)


def dispatch(
    session: Session,
    cycle: Cycle,
    messenger: Messenger,
    *,
    secret: str,
    form_url: str,
    dry_run: bool = False,
    now: datetime | None = None,
) -> DispatchReport:
    """Survey every project active on the last day of ``cycle``."""
    report = DispatchReport(cycle)
    moment = now or datetime.now(UTC)
    closing = cycle.last_day
    query = select(ProjectRow).options(selectinload(ProjectRow.client)).order_by(ProjectRow.id)
    for project in session.scalars(query).all():
        if not (
            project.started_on <= closing
            and (project.ended_on is None or closing < project.ended_on)
        ):
            continue
        client = project.client
        recipient: str | None
        if client.whatsapp_group:
            channel, recipient = "group", client.whatsapp_group
        else:
            channel, recipient = "private", client.whatsapp
        if not recipient:
            report.no_contact += 1
            continue
        request = session.scalar(
            select(SurveyRequestRow).where(
                SurveyRequestRow.project_id == project.id, SurveyRequestRow.cycle == str(cycle)
            )
        )
        if request is None:
            request = SurveyRequestRow(project_id=project.id, cycle=str(cycle), channel=channel)
            session.add(request)
            session.flush()
        elif request.status in DONE:
            report.already_sent += 1
            continue
        message = SurveyMessage(
            recipient=recipient,
            client=client.name,
            project=project.name,
            period=cycle.label_pt(),
            link=survey_link(form_url, sign(request.id, secret, now=moment.timestamp())),
        )
        if dry_run:
            report.previews.append(message)
            continue
        try:
            messenger.send(message)
        except MessagingError as exc:
            report.failed += 1
            logger.warning("survey %s to %s not sent: %s", request.id, mask(recipient), exc)
            request.status = "pending"
            session.commit()
            continue
        request.status = "sent"
        request.sent_at = moment
        session.commit()
        report.sent += 1
    if dry_run:
        session.rollback()
    return report
