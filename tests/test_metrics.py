from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pulso.metrics import MetricValue, company_metrics, person_metrics, retention, window_bounds
from pulso.models import Account, Activity, Answer, Dataset, FeeChange, Person
from pulso.periods import Cycle

NOV = Cycle(2026, 11)
OCT = Cycle(2026, 10)


def account(
    number: int,
    *,
    fee: int = 100_000,
    started: date = date(2026, 1, 1),
    ended: date | None = None,
    changes: tuple[FeeChange, ...] = (),
    manager: int = 1,
    social: int = 2,
) -> Account:
    return Account(
        number, f"P{number}", f"Client {number}", manager, social, fee, started, ended, changes
    )


def test_fee_follows_changes_and_stops_when_inactive() -> None:
    item = account(
        1,
        changes=(FeeChange(date(2026, 6, 1), 120_000), FeeChange(date(2026, 3, 10), 150_000)),
        ended=date(2026, 9, 1),
    )
    assert item.fee_on(date(2026, 3, 9)) == 100_000
    assert item.fee_on(date(2026, 3, 10)) == 150_000
    assert item.fee_on(date(2026, 7, 1)) == 120_000
    assert item.fee_on(date(2026, 9, 1)) == 0  # ends that day
    assert item.fee_on(date(2025, 12, 31)) == 0  # not started yet
    assert item.owner("account_manager") == 1
    assert item.owner("social_media") == 2


def test_retention_without_movement_is_full() -> None:
    nrr, churn = retention([account(1), account(2)], [NOV])
    assert nrr == MetricValue(100.0, 2)
    assert churn == MetricValue(0.0, 2)


def test_retention_counts_lost_revenue_and_logos() -> None:
    nrr, churn = retention([account(1), account(2, ended=date(2026, 11, 20))], [NOV])
    assert nrr.value == 50.0
    assert churn.value == 50.0


def test_new_business_is_not_retention() -> None:
    nrr, churn = retention([account(1), account(2, started=date(2026, 11, 5), fee=900_000)], [NOV])
    assert nrr == MetricValue(100.0, 1)
    assert churn == MetricValue(0.0, 1)


def test_expansion_lifts_nrr_above_100() -> None:
    nrr, _ = retention([account(1, changes=(FeeChange(date(2026, 11, 15), 130_000),))], [NOV])
    assert nrr.value == 130.0


def test_empty_book_has_no_value() -> None:
    assert retention([], [NOV]) == (MetricValue(None, 0), MetricValue(None, 0))


def test_window_bounds() -> None:
    assert window_bounds([Cycle(2026, 3), Cycle(2026, 1)]) == (date(2026, 1, 1), date(2026, 3, 31))
    with pytest.raises(ValueError, match="at least one cycle"):
        window_bounds([])


@given(
    st.lists(st.integers(50_000, 900_000), min_size=1, max_size=20),
    st.lists(st.floats(1.0, 2.0), min_size=20, max_size=20),
)
def test_expansions_without_churn_never_lower_nrr(fees: list[int], factors: list[float]) -> None:
    accounts = [
        account(index, fee=fee, changes=(FeeChange(date(2026, 11, 10), int(fee * factors[index])),))
        for index, fee in enumerate(fees)
    ]
    nrr, churn = retention(accounts, [NOV])
    assert nrr.value is not None
    assert nrr.value >= 100
    assert churn.value == 0


def sample() -> Dataset:
    people = (
        Person(1, "Ana", "account_manager"),
        Person(2, "Bruno", "social_media"),
        Person(3, "Carla", "account_manager"),
    )
    accounts = (account(10, manager=1, social=2), account(11, manager=3, social=2))
    answers = (
        Answer(10, NOV, nps=10, csat=5, manager_score=5, social_media_score=3),
        Answer(10, NOV, nps=6, csat=3, manager_score=4, social_media_score=2),
        Answer(11, NOV, nps=9, csat=4, manager_score=2, social_media_score=5),
        Answer(10, OCT, nps=0, csat=1, manager_score=1, social_media_score=1),
    )
    activities = (
        Activity(1, NOV, tasks_due=20, tasks_on_time=18, renewals_due=2, renewals_won=1, sales=3),
        Activity(1, OCT, tasks_due=10, tasks_on_time=10),
    )
    return Dataset(people, accounts, answers, activities, {NOV: 4})


def test_person_metrics_use_only_their_accounts_and_window() -> None:
    values = person_metrics(sample(), 1, "account_manager", [NOV])
    assert values["csat"] == MetricValue(50.0, 2)
    assert values["nps"] == MetricValue(0.0, 2)
    assert values["person_score"] == MetricValue(4.5, 2)
    assert values["productivity"] == MetricValue(90.0, 20)
    assert values["renewal_rate"] == MetricValue(50.0, 2)
    assert values["sales"] == MetricValue(3.0, 1)
    assert values["nrr"] == MetricValue(100.0, 1)
    assert values["logo_churn"] == MetricValue(0.0, 1)


def test_role_decides_which_rating_counts() -> None:
    values = person_metrics(sample(), 2, "social_media", [NOV])
    assert values["person_score"].value == pytest.approx((3 + 2 + 5) / 3)
    assert values["sales"] == MetricValue(None, 0)


def test_year_to_date_pools_raw_answers() -> None:
    values = person_metrics(sample(), 1, "account_manager", [OCT, NOV])
    assert values["csat"].value == pytest.approx(100 / 3)
    assert values["csat"].samples == 3
    assert values["productivity"].value == pytest.approx(100 * 28 / 30)


def test_company_metrics_include_response_rate() -> None:
    values = company_metrics(sample(), [NOV])
    assert values["responses"] == MetricValue(3.0, 3)
    assert values["response_rate"] == MetricValue(75.0, 4)
    assert values["nrr"] == MetricValue(100.0, 2)
