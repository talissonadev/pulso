import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine

from pulso.api import create_app
from pulso.config import ConfigError, Settings
from pulso.storage.tables import SurveyRequestRow, session_factory
from pulso.surveys.tokens import sign
from tests.helpers import SECRET, sign_body, typeform_payload

HOOK = "typeform-hook-secret"


@pytest.fixture
def client(engine: Engine, agency: dict[str, int], tmp_path: Path) -> Iterator[TestClient]:
    (tmp_path / "index.html").write_text("<h1>Pulso</h1>", encoding="utf-8")
    app = create_app(
        Settings(secret=SECRET, typeform_secret=HOOK), engine=engine, dashboard=tmp_path
    )
    with TestClient(app) as test_client:
        yield test_client


def new_request(engine: Engine, project_id: int) -> int:
    with session_factory(engine)() as session:
        request = SurveyRequestRow(
            project_id=project_id, cycle="2026-11", channel="private", status="sent"
        )
        session.add(request)
        session.commit()
        return request.id


def post(
    client: TestClient, payload: Any = None, *, secret: str = HOOK, raw: bytes | None = None
) -> Any:
    body = raw if raw is not None else json.dumps(payload).encode()
    headers = {"Typeform-Signature": sign_body(body, secret), "Content-Type": "application/json"}
    return client.post("/webhooks/typeform", content=body, headers=headers)


def test_health_and_dashboard(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "Pulso" in client.get("/").text


def test_webhook_stores_each_answer_once(
    client: TestClient, engine: Engine, agency: dict[str, int]
) -> None:
    payload = typeform_payload(sign(new_request(engine, agency["private_project"]), SECRET))
    assert post(client, payload).json() == {"status": "stored"}
    assert post(client, payload).json() == {"status": "duplicate"}


def test_webhook_rejects_a_bad_signature(
    client: TestClient, engine: Engine, agency: dict[str, int]
) -> None:
    payload = typeform_payload(sign(new_request(engine, agency["private_project"]), SECRET))
    assert post(client, payload, secret="wrong").status_code == 401


@pytest.mark.parametrize(("raw", "status"), [(b"not json", 400), (b"{}", 422)])
def test_webhook_rejects_unusable_bodies(client: TestClient, raw: bytes, status: int) -> None:
    assert post(client, raw=raw).status_code == status


def test_webhook_link_errors(client: TestClient, engine: Engine, agency: dict[str, int]) -> None:
    request_id = new_request(engine, agency["private_project"])
    assert post(client, typeform_payload(sign(999, SECRET))).status_code == 404
    expired = sign(request_id, SECRET, ttl_seconds=-1)
    assert post(client, typeform_payload(expired, response_token="r2")).status_code == 410
    forged = sign(request_id, "another-secret-another-secret-123")
    assert post(client, typeform_payload(forged, response_token="r3")).status_code == 403


def test_rankings_and_snapshot(client: TestClient) -> None:
    response = client.get("/rankings/2026-11", params={"scope": "ytd", "role": "social_media"})
    assert response.status_code == 200
    assert response.json()[0]["name"] == "Bruno M."
    assert client.get("/rankings/2026-13").status_code == 422
    assert client.get("/rankings/2026-11", params={"scope": "week"}).status_code == 422
    assert client.get("/snapshot/2026-02").json()["cycles"] == ["2026-01", "2026-02"]


def test_unsigned_webhooks_only_without_a_secret(engine: Engine, agency: dict[str, int]) -> None:
    app = create_app(Settings(secret=SECRET), engine=engine)
    with TestClient(app) as test_client:
        payload = typeform_payload(sign(new_request(engine, agency["private_project"]), SECRET))
        assert test_client.post("/webhooks/typeform", json=payload).json() == {"status": "stored"}


def test_production_settings_are_checked_before_start(engine: Engine) -> None:
    with pytest.raises(ConfigError):
        create_app(Settings(env="production"), engine=engine)
