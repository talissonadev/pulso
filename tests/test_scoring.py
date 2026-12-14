import random
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pulso.metrics import MetricValue
from pulso.scoring import (
    Band,
    MetricRule,
    MetricScore,
    PersonScore,
    Rules,
    RulesError,
    accumulate,
    rank,
    score,
)

CSAT_RULE = MetricRule(
    "csat", "CSAT", bands=(Band(90, 30), Band(80, 20), Band(70, 10)), min_samples=3
)


def person(
    person_id: int, name: str, points: int, csat: float = 90.0, *, counted: bool = True
) -> PersonScore:
    metric = MetricScore("csat", "CSAT", csat, 5, points, 30, counted)
    return PersonScore(person_id, name, "account_manager", (metric,))


def rules_with(**metric: Any) -> dict[str, Any]:
    return {"version": 1, "roles": {"account_manager": {"metrics": [metric]}}}


def test_default_rules_cover_both_teams(rules: Rules) -> None:
    for role in ("account_manager", "social_media"):
        role_rules = rules.for_role(role)
        assert role_rules[0].key == "csat"
        assert all(rule.max_points > 0 for rule in role_rules)
    assert sum(rule.max_points for rule in rules.for_role("account_manager")) == 110


@pytest.mark.parametrize(("value", "points"), [(95, 30), (90, 30), (85, 20), (70, 10), (69.9, 0)])
def test_bands_pay_the_best_band_reached(value: float, points: int) -> None:
    assert CSAT_RULE.points_for(MetricValue(value, 5)) == (points, True)


def test_too_little_data_does_not_count() -> None:
    assert CSAT_RULE.points_for(MetricValue(100, 2)) == (0, False)
    assert CSAT_RULE.points_for(MetricValue(None, 0)) == (0, False)


def test_lower_is_better_bands() -> None:
    data = rules_with(
        key="logo_churn",
        direction="lower",
        bands=[{"threshold": 5, "points": 5}, {"threshold": 0, "points": 10}],
    )
    rule = Rules.from_dict(data).for_role("account_manager")[0]
    assert rule.points_for(MetricValue(0, 4)) == (10, True)
    assert rule.points_for(MetricValue(3, 4)) == (5, True)
    assert rule.points_for(MetricValue(8, 4)) == (0, True)
    assert rule.label == "logo_churn"


def test_per_unit_respects_the_cap() -> None:
    rule = MetricRule("sales", "Vendas", per_unit=5, cap=15)
    assert rule.points_for(MetricValue(2, 1)) == (10, True)
    assert rule.points_for(MetricValue(9, 1)) == (15, True)
    assert rule.max_points == 15


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"roles": {}}, "version"),
        ({"version": True, "roles": {}}, "version"),
        ({"version": 1, "roles": {}}, "roles"),
        (
            {
                "version": 1,
                "roles": {"intern": {"metrics": [{"key": "sales", "per_unit": 1, "cap": 1}]}},
            },
            "unknown role",
        ),
        ({"version": 1, "roles": {"account_manager": {"metrics": []}}}, "at least one metric"),
        ({"version": 1, "roles": {"account_manager": {"metrics": ["csat"]}}}, "must be a table"),
        (rules_with(key="happiness", per_unit=1, cap=1), "unknown metric"),
        (rules_with(key="csat", direction="up", per_unit=1, cap=1), "direction"),
        (rules_with(key="csat", min_samples=-1, per_unit=1, cap=1), "min_samples"),
        (rules_with(key="csat"), "either"),
        (rules_with(key="csat", per_unit=1, cap=1, bands=[]), "either"),
        (rules_with(key="sales", per_unit=0, cap=1), "positive number"),
        (rules_with(key="sales", per_unit=1), "cap"),
        (rules_with(key="csat", bands=[]), "non-empty"),
        (rules_with(key="csat", bands=[{"threshold": "90", "points": 1}]), "threshold"),
        (rules_with(key="csat", bands=[{"threshold": 90, "points": -1}]), "non-negative"),
        (
            rules_with(
                key="csat", bands=[{"threshold": 90, "points": 1}, {"threshold": 90, "points": 2}]
            ),
            "unique",
        ),
        (
            rules_with(
                key="csat", bands=[{"threshold": 90, "points": 5}, {"threshold": 80, "points": 10}]
            ),
            "worse result",
        ),
    ],
)
def test_invalid_rules_are_rejected(data: dict[str, Any], message: str) -> None:
    with pytest.raises(RulesError, match=message):
        Rules.from_dict(data)


def test_duplicate_metrics_are_rejected() -> None:
    metric = {"key": "sales", "per_unit": 1, "cap": 1}
    with pytest.raises(RulesError, match="twice"):
        Rules.from_dict({"version": 1, "roles": {"account_manager": {"metrics": [metric, metric]}}})


def test_rules_load_from_a_file(tmp_path: Path) -> None:
    path = tmp_path / "rules.toml"
    path.write_text(
        'version = 2\n[[roles.social_media.metrics]]\nkey = "sales"\nper_unit = 2\ncap = 6\n',
        encoding="utf-8",
    )
    loaded = Rules.load(path)
    assert loaded.version == 2
    assert loaded.for_role("account_manager") == ()
    path.write_text("version = [", encoding="utf-8")
    with pytest.raises(RulesError, match="invalid TOML"):
        Rules.load(path)


def test_score_applies_each_rule(rules: Rules) -> None:
    values = {
        "csat": MetricValue(92, 5),
        "person_score": MetricValue(4.7, 5),
        "productivity": MetricValue(80, 30),
        "renewal_rate": MetricValue(None, 0),
        "sales": MetricValue(2, 1),
        "nrr": MetricValue(101, 6),
    }
    result = score(rules.for_role("account_manager"), 1, "Ana", "account_manager", values)
    assert {metric.key: metric.points for metric in result.metrics} == {
        "csat": 30,
        "person_score": 15,
        "productivity": 5,
        "renewal_rate": 0,
        "sales": 10,
        "nrr": 12,
    }
    assert result.points == 72
    assert result.max_points == 110
    renewal = result.metric("renewal_rate")
    assert renewal is not None
    assert renewal.counted is False
    assert result.metric("missing") is None


def test_rank_orders_by_points_then_csat_and_shares_true_ties() -> None:
    entries = rank(
        [
            person(1, "Ana", 20, 85),
            person(2, "Bruno", 30, 95),
            person(3, "Carla", 20, 92),
            person(4, "Diego", 20, 85),
            person(5, "Elisa", 5, 99),
        ]
    )
    assert [(entry.rank, entry.score.name) for entry in entries] == [
        (1, "Bruno"),
        (2, "Carla"),
        (3, "Ana"),
        (3, "Diego"),
        (5, "Elisa"),
    ]


def test_people_without_csat_go_after_tied_people_with_it() -> None:
    entries = rank([person(1, "Ana", 10, counted=False), person(2, "Bruno", 10, 50)])
    assert [entry.score.name for entry in entries] == ["Bruno", "Ana"]


@given(
    st.lists(st.tuples(st.integers(0, 50), st.floats(0, 100)), min_size=1, max_size=12),
    st.randoms(use_true_random=False),
)
def test_rank_does_not_depend_on_input_order(
    raw: list[tuple[int, float]], shuffler: random.Random
) -> None:
    people = [
        person(index, f"P{index:02d}", points, csat) for index, (points, csat) in enumerate(raw)
    ]
    shuffled = people[:]
    shuffler.shuffle(shuffled)
    assert {e.score.person_id: e.rank for e in rank(people)} == {
        e.score.person_id: e.rank for e in rank(shuffled)
    }


def test_year_to_date_adds_points_and_shows_pooled_values() -> None:
    january, february = person(1, "Ana", 10, 70.0), person(1, "Ana", 30, 95.0)
    total = accumulate([january, february], {"csat": MetricValue(88.0, 9)})
    metric = total.metric("csat")
    assert metric == MetricScore("csat", "CSAT", 88.0, 9, 40, 60, True)
    assert total.points == january.points + february.points


def test_accumulate_rejects_mixed_input() -> None:
    with pytest.raises(ValueError, match="one person"):
        accumulate([person(1, "Ana", 10), person(2, "Bruno", 10)], {})
    with pytest.raises(ValueError, match="nothing"):
        accumulate([], {})
