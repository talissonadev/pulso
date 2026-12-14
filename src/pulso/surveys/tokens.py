"""Signed, expiring survey links.

A token carries only the survey request id and an expiry, signed with HMAC-SHA256. The link
exposes no personal data, and since the server resolves the request to its project and people,
a respondent cannot change who is being rated (docs/decisions/0002-signed-survey-links.md).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import time

# Answers keep arriving for weeks after the month closes.
DEFAULT_TTL_SECONDS = 45 * 24 * 3600


class InvalidTokenError(ValueError):
    """The token is malformed or its signature does not match."""


class ExpiredTokenError(InvalidTokenError):
    """The token was genuine but is past its expiry."""


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode(text + padding)
    except (binascii.Error, ValueError) as exc:
        raise InvalidTokenError("malformed token") from exc


def _signature(payload: bytes, secret: str) -> bytes:
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).digest()


def sign(
    request_id: int,
    secret: str,
    *,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    now: float | None = None,
) -> str:
    if request_id <= 0:
        raise ValueError("request_id must be positive")
    expires = int((time.time() if now is None else now) + ttl_seconds)
    payload = f"{request_id}.{expires}".encode("ascii")
    return f"{_encode(payload)}.{_encode(_signature(payload, secret))}"


def verify(token: str, secret: str, *, now: float | None = None) -> int:
    """Return the survey request id, or raise InvalidTokenError / ExpiredTokenError."""
    parts = token.split(".")
    if len(parts) != 2:
        raise InvalidTokenError("malformed token")
    payload, signature = _decode(parts[0]), _decode(parts[1])
    if not hmac.compare_digest(signature, _signature(payload, secret)):
        raise InvalidTokenError("bad signature")
    try:
        request_text, expires_text = payload.decode("ascii").split(".")
        request_id, expires = int(request_text), int(expires_text)
    except ValueError as exc:
        raise InvalidTokenError("malformed token") from exc
    if (time.time() if now is None else now) > expires:
        raise ExpiredTokenError("token expired")
    return request_id
