from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from pulso.messaging.base import MessagingError, SurveyMessage
from pulso.periods import Cycle
from pulso.storage.tables import SurveyRequestRow
from pulso.surveys.dispatch import DispatchReport, dispatch, survey_link
from pulso.surveys.tokens import verify
from tests.helpers import SECRET

NOV = Cycle(2026, 11)
FORM = "https://form.typeform.com/to/abc123"
NOW = datetime(2026, 12, 1, 9, tzinfo=UTC)


class FakeMessenger:
    def __init__(self, fail_for: set[str] | None = None) -> None:
        self.sent: list[SurveyMessage] = []
        self.fail_for = fail_for or set()

    def send(self, message: SurveyMessage) -> str:
        if message.recipient in self.fail_for:
            raise MessagingError("provider down")
        self.sent.append(message)
        return f"msg-{len(self.sent)}"


def run(session: Session, messenger: FakeMessenger, **options: Any) -> DispatchReport:
    return dispatch(session, NOV, messenger, secret=SECRET, form_url=FORM, now=NOW, **options)


def test_active_projects_are_surveyed_on_the_right_channel(
    session: Session, agency: dict[str, int]
) -> None:
    messenger = FakeMessenger()
    report = run(session, messenger)
    assert (report.sent, report.no_contact, report.already_sent, report.failed) == (2, 1, 0, 0)
    assert sorted(message.recipient for message in messenger.sent) == [
        "+5500900000002",
        "120363000000000001@g.us",
    ]
    channels = {row.project_id: row.channel for row in session.scalars(select(SurveyRequestRow))}
    assert channels == {agency["group_project"]: "group", agency["private_project"]: "private"}


def test_the_message_carries_a_signed_link(session: Session, agency: dict[str, int]) -> None:
    messenger = FakeMessenger()
    run(session, messenger)
    message = next(item for item in messenger.sent if not item.is_group)
    assert "novembro de 2026" in message.text
    assert "Ótica Olhar" in message.text
    assert message.link.startswith(f"{FORM}#request=")
    request_id = verify(message.link.split("#request=")[1], SECRET, now=NOW.timestamp())
    request = session.get(SurveyRequestRow, request_id)
    assert request is not None
    assert request.project_id == agency["private_project"]
    assert request.status == "sent"


def test_running_twice_never_messages_twice(session: Session, agency: dict[str, int]) -> None:
    run(session, FakeMessenger())
    again = FakeMessenger()
    report = run(session, again)
    assert again.sent == []
    assert report.already_sent == 2


def test_failed_sends_stay_pending_and_are_retried(
    session: Session, agency: dict[str, int]
) -> None:
    report = run(session, FakeMessenger(fail_for={"+5500900000002"}))
    assert (report.sent, report.failed) == (1, 1)
    retry = FakeMessenger()
    report = run(session, retry)
    assert [message.recipient for message in retry.sent] == ["+5500900000002"]
    assert report.already_sent == 1


def test_dry_run_sends_and_stores_nothing(session: Session, agency: dict[str, int]) -> None:
    messenger = FakeMessenger()
    report = run(session, messenger, dry_run=True)
    assert len(report.previews) == 2
    assert messenger.sent == []
    assert session.scalars(select(SurveyRequestRow)).all() == []


def test_survey_link_uses_the_fragment() -> None:
    assert survey_link("https://f.example/x", "t0k") == "https://f.example/x#request=t0k"
