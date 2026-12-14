"""Month and year-to-date rankings over a dataset."""

from __future__ import annotations

from typing import Literal

from pulso.metrics import person_metrics
from pulso.models import Dataset, Role
from pulso.periods import Cycle
from pulso.scoring import PersonScore, RankingEntry, Rules, accumulate, rank, score

Scope = Literal["month", "ytd"]


def month_scores(dataset: Dataset, rules: Rules, cycle: Cycle, role: Role) -> list[PersonScore]:
    role_rules = rules.for_role(role)
    return [
        score(
            role_rules,
            person.id,
            person.name,
            role,
            person_metrics(dataset, person.id, role, [cycle]),
        )
        for person in dataset.people_with_role(role)
    ]


def ytd_scores(dataset: Dataset, rules: Rules, cycle: Cycle, role: Role) -> list[PersonScore]:
    """Points summed from January to ``cycle``; values pooled over the same window."""
    window = cycle.year_to_date()
    monthly = [month_scores(dataset, rules, month, role) for month in window]
    scores = []
    for index, person in enumerate(dataset.people_with_role(role)):
        pooled = person_metrics(dataset, person.id, role, window)
        scores.append(accumulate([month[index] for month in monthly], pooled))
    return scores


def ranking(
    dataset: Dataset, rules: Rules, cycle: Cycle, role: Role, scope: Scope = "month"
) -> list[RankingEntry]:
    if scope == "month":
        return rank(month_scores(dataset, rules, cycle, role))
    return rank(ytd_scores(dataset, rules, cycle, role))
