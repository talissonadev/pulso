from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from pulso.periods import Cycle

cycles = st.builds(Cycle, st.integers(1971, 9998), st.integers(1, 12))


def test_parse_and_format_round_trip() -> None:
    assert str(Cycle.parse("2026-11")) == "2026-11"
    assert Cycle.parse(" 2026-01 ") == Cycle(2026, 1)


@pytest.mark.parametrize("text", ["2026-13", "2026-00", "26-11", "2026/11", "", "2026-1"])
def test_parse_rejects_bad_input(text: str) -> None:
    with pytest.raises(ValueError, match="invalid cycle"):
        Cycle.parse(text)


def test_constructor_validates() -> None:
    with pytest.raises(ValueError, match="month"):
        Cycle(2026, 13)
    with pytest.raises(ValueError, match="year"):
        Cycle(1900, 1)


def test_month_bounds_handle_leap_years() -> None:
    assert Cycle(2028, 2).last_day == date(2028, 2, 29)
    assert Cycle(2026, 2).last_day == date(2026, 2, 28)
    assert Cycle(2026, 11).first_day == date(2026, 11, 1)


def test_navigation_crosses_years() -> None:
    assert Cycle(2026, 12).next() == Cycle(2027, 1)
    assert Cycle(2026, 1).previous() == Cycle(2025, 12)
    assert Cycle(2026, 1) < Cycle(2026, 2) < Cycle(2027, 1)


def test_year_to_date_and_labels() -> None:
    assert Cycle(2026, 3).year_to_date() == [Cycle(2026, 1), Cycle(2026, 2), Cycle(2026, 3)]
    assert Cycle(2026, 3).label_pt() == "março de 2026"
    assert Cycle.containing(date(2026, 5, 17)) == Cycle(2026, 5)


@given(cycles)
def test_round_trips(cycle: Cycle) -> None:
    assert Cycle.parse(str(cycle)) == cycle
    assert cycle.next().previous() == cycle
    assert cycle.year_to_date()[-1] == cycle
