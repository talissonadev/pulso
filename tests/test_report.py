import json
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from pulso.models import ROLES, Dataset
from pulso.periods import Cycle
from pulso.ranking import month_scores, ytd_scores
from pulso.report import build_snapshot, write_snapshot
from pulso.scoring import Rules
from pulso.seed import SeedSummary, seed
from pulso.storage.repository import load_dataset
from pulso.storage.tables import ClientRow, create_schema, make_engine, session_factory

NOV = Cycle(2026, 11)


def seeded(seed_value: int = 7) -> tuple[SeedSummary, Dataset, list[str]]:
    engine = make_engine("sqlite://")
    create_schema(engine)
    try:
        with session_factory(engine)() as session:
            summary = seed(session, seed=seed_value)
            phones = [phone for phone in session.scalars(select(ClientRow.whatsapp)) if phone]
            return summary, load_dataset(session), phones
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def sample() -> tuple[SeedSummary, Dataset, list[str]]:
    return seeded()


def test_sample_data_is_deterministic(rules: Rules) -> None:
    first, second, other = seeded()[1], seeded()[1], seeded(seed_value=8)[1]
    assert build_snapshot(first, rules, NOV) == build_snapshot(second, rules, NOV)
    assert build_snapshot(other, rules, NOV) != build_snapshot(first, rules, NOV)


def test_sample_data_is_plausible_and_unreachable(
    sample: tuple[SeedSummary, Dataset, list[str]],
) -> None:
    summary, dataset, phones = sample
    assert (summary.people, summary.projects) == (11, 36)
    assert 0 < summary.responses < summary.requests
    assert len(dataset.answers) == summary.responses
    assert phones
    assert all(phone.startswith("+5500") for phone in phones)  # area code 00 does not exist


def test_seed_checks_the_month_count(session: Session) -> None:
    with pytest.raises(ValueError, match="months"):
        seed(session, months=13)


def test_year_to_date_points_are_the_sum_of_monthly_points(
    sample: tuple[SeedSummary, Dataset, list[str]], rules: Rules
) -> None:
    dataset = sample[1]
    for role in ROLES:
        monthly = [month_scores(dataset, rules, cycle, role) for cycle in NOV.year_to_date()]
        for person in ytd_scores(dataset, rules, NOV, role):
            assert person.points == sum(
                item.points
                for month in monthly
                for item in month
                if item.person_id == person.person_id
            )


def test_snapshot_shape(sample: tuple[SeedSummary, Dataset, list[str]], rules: Rules) -> None:
    snapshot = build_snapshot(sample[1], rules, NOV, company="Cidadela")
    assert snapshot["company"] == {"name": "Cidadela", "fictional": True}
    assert snapshot["cycles"][0] == "2026-01"
    assert snapshot["cycles"][-1] == "2026-11"
    period = snapshot["periods"]["2026-11"]
    assert period["label"] == "novembro de 2026"
    for scope in ("month", "ytd"):
        for role in ROLES:
            points = [entry["points"] for entry in period[scope][role]]
            assert period[scope][role][0]["rank"] == 1
            assert points == sorted(points, reverse=True)
    assert set(period["overall"]["month"]) == {
        "csat",
        "nps",
        "responses",
        "response_rate",
        "nrr",
        "logo_churn",
    }


def test_write_snapshot_creates_json_and_script(
    tmp_path: Path, sample: tuple[SeedSummary, Dataset, list[str]], rules: Rules
) -> None:
    snapshot = build_snapshot(sample[1], rules, Cycle(2026, 2))
    json_path, script_path = write_snapshot(snapshot, tmp_path / "data" / "pulso.json")
    assert json.loads(json_path.read_text(encoding="utf-8"))["cycles"] == ["2026-01", "2026-02"]
    assert script_path.read_text(encoding="utf-8").startswith("window.PULSO_DATA = {")
