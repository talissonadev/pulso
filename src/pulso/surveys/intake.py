"""Receive form answers (Typeform webhook format) and store each one exactly once.

Retried webhooks and a second answer to the same survey are ignored, so the intake can be
called any number of times with the same event (docs/decisions/0005-idempotent-intake.md).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pulso.storage.tables import SurveyRequestRow, SurveyResponseRow
from pulso.surveys.tokens import verify

Outcome = Literal["stored", "duplicate"]

MAX_FEEDBACK_LENGTH = 2000
MAX_EXTERNAL_ID_LENGTH = 64
SCALES: dict[str, tuple[int, int]] = {
    "nps": (0, 10),
    "csat": (1, 5),
    "manager_score": (1, 5),
    "social_media_score": (1, 5),
}


class PayloadError(ValueError):
    """The webhook body is not a usable form response."""


class UnknownRequestError(LookupError):
    """The link is genuine but its survey request does not exist."""


@dataclass(frozen=True)
class FormAnswer:
    external_id: str
    request_token: str
    nps: int
    csat: int
    manager_score: int
    social_media_score: int
    feedback: str | None
    answered_at: datetime


def verify_signature(raw_body: bytes, header: str | None, secret: str) -> bool:
    """Check ``Typeform-Signature: sha256=<base64 of HMAC-SHA256(secret, raw body)>``."""
    if not header or not header.startswith("sha256="):
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).digest()
    expected = "sha256=" + base64.b64encode(digest).decode("ascii")
    return hmac.compare_digest(expected.encode("ascii"), header.encode("utf-8"))


def parse_typeform(payload: object) -> FormAnswer:
    """Read the answers by field reference: nps, csat, manager_score, social_media_score, feedback.

    The survey request travels in the hidden field ``request``.
    """
    if not isinstance(payload, dict):
        raise PayloadError("body must be a JSON object")
    response = payload.get("form_response")
    if not isinstance(response, dict):
        raise PayloadError("missing 'form_response'")
    external_id = response.get("token")
    if not isinstance(external_id, str) or not 0 < len(external_id) <= MAX_EXTERNAL_ID_LENGTH:
        raise PayloadError("missing or oversized response token")
    hidden = response.get("hidden")
    request_token = hidden.get("request") if isinstance(hidden, dict) else None
    if not isinstance(request_token, str) or not request_token:
        raise PayloadError("missing hidden field 'request'")
    answers = response.get("answers")
    if not isinstance(answers, list):
        raise PayloadError("missing 'answers'")
    by_ref: dict[str, object] = {}
    for answer in answers:
        if not isinstance(answer, dict):
            continue
        field = answer.get("field")
        ref = field.get("ref") if isinstance(field, dict) else None
        kind = answer.get("type")
        if isinstance(ref, str) and isinstance(kind, str):
            by_ref[ref] = answer.get(kind)
    scores = {name: _score(by_ref, name, low, high) for name, (low, high) in SCALES.items()}
    feedback = by_ref.get("feedback")
    text = feedback.strip()[:MAX_FEEDBACK_LENGTH] if isinstance(feedback, str) else ""
    return FormAnswer(
        external_id=external_id,
        request_token=request_token,
        nps=scores["nps"],
        csat=scores["csat"],
        manager_score=scores["manager_score"],
        social_media_score=scores["social_media_score"],
        feedback=text or None,
        answered_at=_timestamp(response.get("submitted_at")),
    )


def _score(by_ref: dict[str, object], name: str, low: int, high: int) -> int:
    value = by_ref.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise PayloadError(f"answer {name!r} must be an integer")
    if not low <= value <= high:
        raise PayloadError(f"answer {name!r} must be between {low} and {high}")
    return value


def _timestamp(value: object) -> datetime:
    if not isinstance(value, str):
        return datetime.now(UTC)
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise PayloadError("invalid 'submitted_at'") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def store_answer(
    session: Session, answer: FormAnswer, secret: str, *, now: float | None = None
) -> Outcome:
    """Verify the link, attribute the answer server-side and store it once."""
    request_id = verify(answer.request_token, secret, now=now)
    seen = select(SurveyResponseRow.id).where(SurveyResponseRow.external_id == answer.external_id)
    if session.scalar(seen) is not None:
        return "duplicate"
    request = session.get(SurveyRequestRow, request_id)
    if request is None:
        raise UnknownRequestError(f"survey request {request_id} does not exist")
    answered = select(SurveyResponseRow.id).where(SurveyResponseRow.request_id == request.id)
    if session.scalar(answered) is not None:
        return "duplicate"
    session.add(
        SurveyResponseRow(
            request_id=request.id,
            external_id=answer.external_id,
            nps=answer.nps,
            csat=answer.csat,
            manager_score=answer.manager_score,
            social_media_score=answer.social_media_score,
            feedback=answer.feedback,
            answered_at=answer.answered_at,
        )
    )
    request.status = "answered"
    try:
        session.commit()
    except IntegrityError:  # a concurrent delivery of the same answer won the race
        session.rollback()
        return "duplicate"
    return "stored"
