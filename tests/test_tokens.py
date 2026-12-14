import base64
import hashlib
import hmac

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pulso.surveys.tokens import ExpiredTokenError, InvalidTokenError, sign, verify

SECRET = "s" * 40
NOW = 1_800_000_000.0


def encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


@given(st.integers(1, 2**40))
def test_round_trip(request_id: int) -> None:
    assert verify(sign(request_id, SECRET, now=NOW), SECRET, now=NOW) == request_id


def test_tokens_expire() -> None:
    token = sign(1, SECRET, ttl_seconds=60, now=NOW)
    assert verify(token, SECRET, now=NOW + 60) == 1
    with pytest.raises(ExpiredTokenError):
        verify(token, SECRET, now=NOW + 61)


def test_wrong_secret_is_rejected() -> None:
    with pytest.raises(InvalidTokenError, match="signature"):
        verify(sign(1, SECRET, now=NOW), "x" * 40, now=NOW)


def test_changing_the_request_breaks_the_signature() -> None:
    _, signature = sign(7, SECRET, now=NOW).split(".")
    forged_payload = sign(8, SECRET, now=NOW).split(".")[0]
    with pytest.raises(InvalidTokenError, match="signature"):
        verify(f"{forged_payload}.{signature}", SECRET, now=NOW)


@pytest.mark.parametrize("token", ["", "abc", "a.b.c", "!!!.???", "bm90LWEtbnVtYmVy.c2ln", "é.é"])
def test_malformed_tokens_are_rejected(token: str) -> None:
    with pytest.raises(InvalidTokenError):
        verify(token, SECRET, now=NOW)


def test_signed_garbage_is_still_rejected() -> None:
    payload = b"not-a-token"
    signature = hmac.new(SECRET.encode(), payload, hashlib.sha256).digest()
    with pytest.raises(InvalidTokenError, match="malformed"):
        verify(f"{encode(payload)}.{encode(signature)}", SECRET, now=NOW)


def test_request_ids_must_be_positive() -> None:
    with pytest.raises(ValueError, match="positive"):
        sign(0, SECRET)
