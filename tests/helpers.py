"""Builders shared by the tests."""

from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Any

SECRET = "test-secret-with-more-than-thirty-two-characters"


def typeform_payload(
    request_token: str,
    *,
    response_token: str = "resp-1",
    nps: object = 9,
    csat: object = 5,
    manager: object = 5,
    social: object = 4,
    feedback: str | None = "Ótimo mês",
    submitted_at: str = "2026-12-03T14:00:00Z",
) -> dict[str, Any]:
    """A Typeform ``form_response`` webhook body, shaped like the real one."""
    answers: list[Any] = [
        {
            "type": "number",
            "number": nps,
            "field": {"id": "f1", "type": "opinion_scale", "ref": "nps"},
        },
        {"type": "number", "number": csat, "field": {"id": "f2", "type": "rating", "ref": "csat"}},
        {
            "type": "number",
            "number": manager,
            "field": {"id": "f3", "type": "rating", "ref": "manager_score"},
        },
        {
            "type": "number",
            "number": social,
            "field": {"id": "f4", "type": "rating", "ref": "social_media_score"},
        },
    ]
    if feedback is not None:
        answers.append(
            {
                "type": "text",
                "text": feedback,
                "field": {"id": "f5", "type": "long_text", "ref": "feedback"},
            }
        )
    return {
        "event_id": "evt-1",
        "event_type": "form_response",
        "form_response": {
            "form_id": "abc123",
            "token": response_token,
            "submitted_at": submitted_at,
            "hidden": {"request": request_token},
            "answers": answers,
        },
    }


def sign_body(body: bytes, secret: str) -> str:
    """The ``Typeform-Signature`` header Typeform would send for ``body``."""
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()
    return "sha256=" + base64.b64encode(digest).decode("ascii")
