"""The snapshot behind the dashboard: every month of the year so far, both rankings, both teams."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pulso import __version__
from pulso.metrics import MetricValue, company_metrics
from pulso.models import ROLES, Dataset
from pulso.periods import Cycle
from pulso.ranking import ranking
from pulso.scoring import MetricScore, RankingEntry, Rules

SCHEMA_VERSION = 1


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def metric_to_dict(metric: MetricScore) -> dict[str, Any]:
    return {
        "key": metric.key,
        "label": metric.label,
        "value": _round(metric.value),
        "samples": metric.samples,
        "points": metric.points,
        "max_points": metric.max_points,
        "counted": metric.counted,
    }


def entry_to_dict(entry: RankingEntry) -> dict[str, Any]:
    person = entry.score
    return {
        "rank": entry.rank,
        "id": person.person_id,
        "name": person.name,
        "points": person.points,
        "max_points": person.max_points,
        "metrics": [metric_to_dict(metric) for metric in person.metrics],
    }


def _overall(values: dict[str, MetricValue]) -> dict[str, Any]:
    return {
        key: {"value": _round(item.value), "samples": item.samples} for key, item in values.items()
    }


def build_snapshot(
    dataset: Dataset, rules: Rules, until: Cycle, *, company: str = "Cidadela"
) -> dict[str, Any]:
    """Rankings and company KPIs for every month from January to ``until``.

    The output is deterministic (no timestamps), so a regenerated file only changes when the
    numbers do.
    """
    cycles = until.year_to_date()
    periods: dict[str, Any] = {}
    for cycle in cycles:
        periods[str(cycle)] = {
            "label": cycle.label_pt(),
            "month": {
                role: [entry_to_dict(e) for e in ranking(dataset, rules, cycle, role, "month")]
                for role in ROLES
            },
            "ytd": {
                role: [entry_to_dict(e) for e in ranking(dataset, rules, cycle, role, "ytd")]
                for role in ROLES
            },
            "overall": {
                "month": _overall(company_metrics(dataset, [cycle])),
                "ytd": _overall(company_metrics(dataset, cycle.year_to_date())),
            },
        }
    return {
        "schema": SCHEMA_VERSION,
        "generator": f"pulso {__version__}",
        "company": {"name": company, "fictional": True},
        "cycles": [str(cycle) for cycle in cycles],
        "rules": {
            role: [
                {"key": rule.key, "label": rule.label, "max_points": rule.max_points}
                for rule in rules.for_role(role)
            ]
            for role in ROLES
        },
        "periods": periods,
    }


def write_snapshot(snapshot: dict[str, Any], out: Path) -> tuple[Path, Path]:
    """Write ``out`` as JSON, plus a ``.js`` twin that works when the page is opened from disk."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    script = out.with_suffix(".js")
    compact = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    script.write_text(f"window.PULSO_DATA = {compact};\n", encoding="utf-8")
    return out, script
