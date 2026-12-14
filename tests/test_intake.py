from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pulso.storage.tables import SurveyRequestRow, SurveyResponseRow
from pulso.surveys.intake import (
    PayloadError,
    UnknownRequestError,
    parse_typeform,
    store_answer,
    verify_signature,
)
from pulso.surveys.tokens import ExpiredTokenError, sign
from tests.helpers import SECRET, sign_body, typeform_payload


def make_request(session: Session, project_id: int) -> SurveyRequestRow:
    request = SurveyRequestRow(
        project_id=project_id, cycle="2026-11", channel="private", status="sent"
    )
    session.add(request)
    session.commit()
    return request


def test_parse_reads_answers_by_reference() -> None:
    answer = parse_typeform(typeform_payload("tok", feedback="  Ótimo mês  "))
    assert (answer.nps, answer.csat, answer.manager_score, answer.social_media_score) == (
        9,
        5,
        5,
        4,
    )
    assert answer.feedback == "Ótimo mês"
    assert answer.answered_at == datetime(2026, 12, 3, 14, tzinfo=UTC)
    assert (answer.request_token, answer.external_id) == ("tok", "resp-1")


def test_feedback_is_optional_and_bounded() -> None:
    assert parse_typeform(typeform_payload("tok", feedback=None)).feedback is None
    assert parse_typeform(typeform_payload("tok", feedback="   ")).feedback is None
    long_feedback = parse_typeform(typeform_payload("tok", feedback="x" * 5000)).feedback
    assert long_feedback is not None
    assert len(long_feedback) == 2000


def test_timestamps() -> None:
    payload = typeform_payload("tok")
    del payload["form_response"]["submitted_at"]
    assert parse_typeform(payload).answered_at.tzinfo is not None
    naive = parse_typeform(typeform_payload("tok", submitted_at="2026-12-03T14:00:00"))
    assert naive.answered_at.tzinfo == UTC


def test_unrelated_answers_are_ignored() -> None:
    payload = typeform_payload("tok")
    payload["form_response"]["answers"] += ["noise", {"type": "boolean", "boolean": True}]
    assert parse_typeform(payload).nps == 9


Mutation = Callable[[dict[str, Any]], object]


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda p: p.clear(), "form_response"),
        (lambda p: p["form_response"].pop("token"), "response token"),
        (lambda p: p["form_response"].update(token="x" * 65), "response token"),
        (lambda p: p["form_response"].pop("hidden"), "hidden field"),
        (lambda p: p["form_response"].update(answers="none"), "answers"),
        (lambda p: p["form_response"]["answers"].pop(0), "nps"),
        (lambda p: p["form_response"]["answers"][1].update(number=6), "csat"),
        (lambda p: p["form_response"]["answers"][0].update(number="9"), "integer"),
        (lambda p: p["form_response"]["answers"][0].update(number=True), "integer"),
        (lambda p: p["form_response"].update(submitted_at="yesterday"), "submitted_at"),
    ],
)
def test_unusable_payloads_are_rejected(mutate: Mutation, message: str) -> None:
    payload = typeform_payload("tok")
    mutate(payload)
    with pytest.raises(PayloadError, match=message):
        parse_typeform(payload)


def test_body_must_be_an_object() -> None:
    with pytest.raises(PayloadError, match="JSON object"):
        parse_typeform([])


def test_signature_verification() -> None:
    body = b'{"a": 1}'
    assert verify_signature(body, sign_body(body, "hook"), "hook")
    assert not verify_signature(body, sign_body(body, "other"), "hook")
    assert not verify_signature(body + b" ", sign_body(body, "hook"), "hook")
    assert not verify_signature(body, None, "hook")
    assert not verify_signature(body, "md5=abc", "hook")
    assert not verify_signature(body, "sha256=çã", "hook")


def test_answers_are_stored_once(session: Session, agency: dict[str, int]) -> None:
    request = make_request(session, agency["private_project"])
    answer = parse_typeform(typeform_payload(sign(request.id, SECRET)))
    assert store_answer(session, answer, SECRET) == "stored"
    assert store_answer(session, answer, SECRET) == "duplicate"  # webhook retried
    second = parse_typeform(typeform_payload(sign(request.id, SECRET), response_token="resp-2"))
    assert store_answer(session, second, SECRET) == "duplicate"  # second answer to the survey
    assert session.scalar(select(func.count()).select_from(SurveyResponseRow)) == 1
    stored = session.get(SurveyRequestRow, request.id)
    assert stored is not None
    assert stored.status == "answered"


def test_unknown_request(session: Session) -> None:
    answer = parse_typeform(typeform_payload(sign(999, SECRET)))
    with pytest.raises(UnknownRequestError):
        store_answer(session, answer, SECRET)


def test_expired_link(session: Session, agency: dict[str, int]) -> None:
    request = make_request(session, agency["private_project"])
    token = sign(request.id, SECRET, ttl_seconds=10, now=1_000.0)
    with pytest.raises(ExpiredTokenError):
        store_answer(session, parse_typeform(typeform_payload(token)), SECRET, now=2_000.0)


def test_a_concurrent_duplicate_is_reported_not_raised(
    session: Session, agency: dict[str, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another worker stores the same answer between our check and our commit."""
    request = make_request(session, agency["private_project"])
    answer = parse_typeform(typeform_payload(sign(request.id, SECRET)))

    def racing_commit() -> None:
        raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed"))

    monkeypatch.setattr(session, "commit", racing_commit)
    assert store_answer(session, answer, SECRET) == "duplicate"
