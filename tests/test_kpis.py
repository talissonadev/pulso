import pytest
from hypothesis import given
from hypothesis import strategies as st

from pulso import kpis

nps_scores = st.lists(st.integers(0, 10), min_size=1, max_size=200)
csat_scores = st.lists(st.integers(1, 5), min_size=1, max_size=200)


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        ([10, 9, 10], 100.0),
        ([0, 3, 6], -100.0),
        ([7, 8], 0.0),
        ([10, 0, 8, 8], 0.0),
        ([9, 9, 9, 2], 50.0),
    ],
)
def test_nps(scores: list[int], expected: float) -> None:
    assert kpis.nps(scores) == pytest.approx(expected)


def test_csat_counts_four_and_five_as_satisfied() -> None:
    assert kpis.csat([5, 4, 3, 2]) == 50.0


def test_empty_inputs_have_no_value() -> None:
    assert kpis.nps([]) is None
    assert kpis.csat([]) is None
    assert kpis.mean([]) is None
    assert kpis.percentage(1, 0) is None


def test_out_of_range_scores_are_rejected() -> None:
    with pytest.raises(ValueError, match="NPS"):
        kpis.nps([11])
    with pytest.raises(ValueError, match="CSAT"):
        kpis.csat([0])


@given(nps_scores)
def test_nps_stays_in_range(scores: list[int]) -> None:
    value = kpis.nps(scores)
    assert value is not None
    assert -100 <= value <= 100


@given(csat_scores)
def test_csat_stays_in_range(scores: list[int]) -> None:
    value = kpis.csat(scores)
    assert value is not None
    assert 0 <= value <= 100


@given(csat_scores, csat_scores)
def test_pooled_csat_weights_each_answer_equally(first: list[int], second: list[int]) -> None:
    pooled = kpis.csat(first + second)
    first_value, second_value = kpis.csat(first), kpis.csat(second)
    assert pooled is not None
    assert first_value is not None
    assert second_value is not None
    weighted = (first_value * len(first) + second_value * len(second)) / (len(first) + len(second))
    assert pooled == pytest.approx(weighted)


def test_averaging_monthly_percentages_would_be_wrong() -> None:
    """ADR 0004: one happy answer in a quiet month must not outweigh nine unhappy ones."""
    quiet, busy = [5], [2] * 9
    quiet_value, busy_value = kpis.csat(quiet), kpis.csat(busy)
    assert quiet_value is not None
    assert busy_value is not None
    assert (quiet_value + busy_value) / 2 == 50.0
    assert kpis.csat(quiet + busy) == pytest.approx(10.0)
