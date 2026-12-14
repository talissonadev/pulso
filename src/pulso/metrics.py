"""Every metric the rules can score, computed per person over a window of cycles."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from pulso import kpis
from pulso.models import Account, Dataset, Role
from pulso.periods import Cycle

METRICS: tuple[str, ...] = (
    "csat",
    "nps",
    "person_score",
    "productivity",
    "renewal_rate",
    "sales",
    "nrr",
    "logo_churn",
)


@dataclass(frozen=True)
class MetricValue:
    """A metric and how much data stands behind it (answers, tasks, renewals or accounts)."""

    value: float | None
    samples: int


NO_DATA = MetricValue(None, 0)


def window_bounds(window: Sequence[Cycle]) -> tuple[date, date]:
    if not window:
        raise ValueError("a window needs at least one cycle")
    ordered = sorted(window)
    return ordered[0].first_day, ordered[-1].last_day


def retention(
    accounts: Sequence[Account], window: Sequence[Cycle]
) -> tuple[MetricValue, MetricValue]:
    """Net revenue retention and logo churn of the accounts active when the window opens.

    Accounts that start inside the window are new business, not retention, so they stay out.
    """
    start, end = window_bounds(window)
    cohort = [account for account in accounts if account.is_active_on(start)]
    starting = sum(account.fee_on(start) for account in cohort)
    ending = sum(account.fee_on(end) for account in cohort)
    lost = sum(1 for account in cohort if not account.is_active_on(end))
    size = len(cohort)
    return (
        MetricValue(kpis.percentage(ending, starting), size),
        MetricValue(kpis.percentage(lost, size), size),
    )


def person_metrics(
    dataset: Dataset, person_id: int, role: Role, window: Sequence[Cycle]
) -> dict[str, MetricValue]:
    """All metrics for one person, over the accounts they answer for in ``role``."""
    cycles = set(window)
    book = [account for account in dataset.accounts if account.owner(role) == person_id]
    book_ids = {account.id for account in book}
    answers = [a for a in dataset.answers if a.account_id in book_ids and a.cycle in cycles]
    activity = [a for a in dataset.activities if a.person_id == person_id and a.cycle in cycles]
    tasks_due = sum(item.tasks_due for item in activity)
    on_time = sum(item.tasks_on_time for item in activity)
    renewals_due = sum(item.renewals_due for item in activity)
    renewals_won = sum(item.renewals_won for item in activity)
    sales = float(sum(item.sales for item in activity)) if activity else None
    nrr, logo_churn = retention(book, window)
    count = len(answers)
    return {
        "csat": MetricValue(kpis.csat(answer.csat for answer in answers), count),
        "nps": MetricValue(kpis.nps(answer.nps for answer in answers), count),
        "person_score": MetricValue(kpis.mean(a.person_score(role) for a in answers), count),
        "productivity": MetricValue(kpis.percentage(on_time, tasks_due), tasks_due),
        "renewal_rate": MetricValue(kpis.percentage(renewals_won, renewals_due), renewals_due),
        "sales": MetricValue(sales, len(activity)),
        "nrr": nrr,
        "logo_churn": logo_churn,
    }


def company_metrics(dataset: Dataset, window: Sequence[Cycle]) -> dict[str, MetricValue]:
    """The same picture for the whole company, plus survey response numbers."""
    cycles = set(window)
    answers = [answer for answer in dataset.answers if answer.cycle in cycles]
    sent = sum(dataset.surveys_sent.get(cycle, 0) for cycle in cycles)
    nrr, logo_churn = retention(dataset.accounts, window)
    count = len(answers)
    return {
        "csat": MetricValue(kpis.csat(answer.csat for answer in answers), count),
        "nps": MetricValue(kpis.nps(answer.nps for answer in answers), count),
        "responses": MetricValue(float(count), count),
        "response_rate": MetricValue(kpis.percentage(count, sent), sent),
        "nrr": nrr,
        "logo_churn": logo_churn,
    }
