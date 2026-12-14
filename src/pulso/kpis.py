"""KPI formulas over raw values.

Month and year-to-date figures share these functions. Year-to-date numbers are computed from
pooled raw values, never by averaging monthly percentages: twelve monthly CSATs built on very
different numbers of answers do not average into the year's CSAT
(docs/decisions/0004-year-to-date.md).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

NPS_PROMOTER_MIN = 9
NPS_DETRACTOR_MAX = 6
CSAT_SATISFIED_MIN = 4


def _check_range(values: Sequence[int], low: int, high: int, name: str) -> None:
    for value in values:
        if not low <= value <= high:
            raise ValueError(f"{name} score {value} is outside {low}..{high}")


def nps(scores: Iterable[int]) -> float | None:
    """Net Promoter Score, -100 to 100: % promoters (9-10) minus % detractors (0-6)."""
    values = list(scores)
    if not values:
        return None
    _check_range(values, 0, 10, "NPS")
    promoters = sum(1 for value in values if value >= NPS_PROMOTER_MIN)
    detractors = sum(1 for value in values if value <= NPS_DETRACTOR_MAX)
    return 100 * (promoters - detractors) / len(values)


def csat(scores: Iterable[int]) -> float | None:
    """CSAT, 0 to 100: the share of answers that are 4 or 5 on a 1-5 scale."""
    values = list(scores)
    if not values:
        return None
    _check_range(values, 1, 5, "CSAT")
    return 100 * sum(1 for value in values if value >= CSAT_SATISFIED_MIN) / len(values)


def mean(values: Iterable[float]) -> float | None:
    items = list(values)
    return sum(items) / len(items) if items else None


def percentage(part: float, whole: float) -> float | None:
    """``part`` as a percentage of ``whole``, or None when there is nothing to measure."""
    if whole <= 0:
        return None
    return 100 * part / whole
