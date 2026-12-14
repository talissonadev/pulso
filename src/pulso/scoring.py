"""Turn metrics into points with rules kept as data, then rank people.

The default rules live in ``rules/default.toml``. Changing what a metric is worth never
requires touching code (docs/decisions/0001-rules-as-data.md).
"""

from __future__ import annotations

import math
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib import resources
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal, TypeGuard, cast

from pulso.metrics import METRICS, NO_DATA, MetricValue
from pulso.models import ROLES, Role

Direction = Literal["higher", "lower"]


class RulesError(ValueError):
    """The rules file is invalid."""


@dataclass(frozen=True)
class Band:
    threshold: float
    points: int


@dataclass(frozen=True)
class MetricRule:
    """How one metric earns points: by bands of value, or per unit up to a cap."""

    key: str
    label: str
    direction: Direction = "higher"
    bands: tuple[Band, ...] = ()
    per_unit: float | None = None
    cap: int | None = None
    min_samples: int = 0

    @property
    def max_points(self) -> int:
        if self.per_unit is not None:
            return self.cap or 0
        return max(band.points for band in self.bands)

    def points_for(self, metric: MetricValue) -> tuple[int, bool]:
        """Points earned, and whether there was enough data for the metric to count."""
        if metric.value is None or metric.samples < self.min_samples:
            return 0, False
        if self.per_unit is not None:
            earned = math.floor(metric.value * self.per_unit)
            return max(0, min(earned, self.max_points)), True
        for band in self.bands:
            if self._reaches(metric.value, band.threshold):
                return band.points, True
        return 0, True

    def _reaches(self, value: float, threshold: float) -> bool:
        return value >= threshold if self.direction == "higher" else value <= threshold


@dataclass(frozen=True)
class Rules:
    version: int
    roles: Mapping[Role, tuple[MetricRule, ...]]

    def for_role(self, role: Role) -> tuple[MetricRule, ...]:
        return self.roles.get(role, ())

    @classmethod
    def load(cls, path: str | Path | None = None) -> Rules:
        """Load rules from a TOML file, or the packaged defaults."""
        if path is None:
            source = resources.files("pulso").joinpath("rules", "default.toml")
            text = source.read_text(encoding="utf-8")
        else:
            text = Path(path).read_text(encoding="utf-8")
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise RulesError(f"invalid TOML: {exc}") from exc
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Rules:
        version = data.get("version")
        if not _is_int(version):
            raise RulesError("'version' must be an integer")
        raw_roles = data.get("roles")
        if not isinstance(raw_roles, dict) or not raw_roles:
            raise RulesError("'roles' must be a non-empty table")
        roles: dict[Role, tuple[MetricRule, ...]] = {}
        for name, body in raw_roles.items():
            if name not in ROLES:
                raise RulesError(f"unknown role {name!r}; expected one of {', '.join(ROLES)}")
            metrics = body.get("metrics") if isinstance(body, dict) else None
            if not isinstance(metrics, list) or not metrics:
                raise RulesError(f"role {name!r} needs at least one metric")
            parsed = tuple(_parse_metric(name, item) for item in metrics)
            keys = [rule.key for rule in parsed]
            if len(set(keys)) != len(keys):
                raise RulesError(f"role {name!r} lists the same metric twice")
            roles[cast(Role, name)] = parsed
        return cls(version=version, roles=roles)


def _is_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> TypeGuard[float]:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _parse_metric(role: str, item: object) -> MetricRule:
    if not isinstance(item, dict):
        raise RulesError(f"role {role!r}: each metric must be a table")
    key = item.get("key")
    where = f"role {role!r}, metric {key!r}"
    if key not in METRICS:
        raise RulesError(f"{where}: unknown metric; expected one of {', '.join(METRICS)}")
    label = str(item.get("label", key))
    direction = item.get("direction", "higher")
    if direction not in ("higher", "lower"):
        raise RulesError(f"{where}: direction must be 'higher' or 'lower'")
    min_samples = item.get("min_samples", 0)
    if not _is_int(min_samples) or min_samples < 0:
        raise RulesError(f"{where}: min_samples must be a non-negative integer")
    if ("bands" in item) == ("per_unit" in item):
        raise RulesError(f"{where}: use either 'bands' or 'per_unit'")
    name, chosen = str(key), cast(Direction, direction)
    if "per_unit" in item:
        per_unit, cap = item["per_unit"], item.get("cap")
        if not _is_number(per_unit) or per_unit <= 0:
            raise RulesError(f"{where}: per_unit must be a positive number")
        if not _is_int(cap) or cap <= 0:
            raise RulesError(f"{where}: per_unit rules need a positive integer 'cap'")
        return MetricRule(
            name, label, chosen, per_unit=float(per_unit), cap=cap, min_samples=min_samples
        )
    bands = _parse_bands(where, item["bands"], chosen)
    return MetricRule(name, label, chosen, bands=bands, min_samples=min_samples)


def _parse_bands(where: str, raw: object, direction: Direction) -> tuple[Band, ...]:
    if not isinstance(raw, list) or not raw:
        raise RulesError(f"{where}: bands must be a non-empty list")
    bands: list[Band] = []
    for entry in raw:
        threshold = entry.get("threshold") if isinstance(entry, dict) else None
        points = entry.get("points") if isinstance(entry, dict) else None
        if not _is_number(threshold):
            raise RulesError(f"{where}: each band needs a numeric 'threshold'")
        if not _is_int(points) or points < 0:
            raise RulesError(f"{where}: band points must be a non-negative integer")
        bands.append(Band(float(threshold), points))
    if len({band.threshold for band in bands}) != len(bands):
        raise RulesError(f"{where}: band thresholds must be unique")
    # Best band first, so the first band a value reaches is the one that pays.
    bands.sort(key=lambda band: band.threshold, reverse=direction == "higher")
    if any(worse.points > better.points for better, worse in pairwise(bands)):
        raise RulesError(f"{where}: a worse result cannot earn more points than a better one")
    return tuple(bands)


@dataclass(frozen=True)
class MetricScore:
    key: str
    label: str
    value: float | None
    samples: int
    points: int
    max_points: int
    counted: bool


@dataclass(frozen=True)
class PersonScore:
    person_id: int
    name: str
    role: Role
    metrics: tuple[MetricScore, ...]

    @property
    def points(self) -> int:
        return sum(metric.points for metric in self.metrics)

    @property
    def max_points(self) -> int:
        return sum(metric.max_points for metric in self.metrics)

    def metric(self, key: str) -> MetricScore | None:
        return next((metric for metric in self.metrics if metric.key == key), None)


def score(
    rules: Sequence[MetricRule],
    person_id: int,
    name: str,
    role: Role,
    values: Mapping[str, MetricValue],
) -> PersonScore:
    """Apply one role's rules to one person's metrics."""
    metrics = []
    for rule in rules:
        value = values.get(rule.key, NO_DATA)
        points, counted = rule.points_for(value)
        metrics.append(
            MetricScore(
                key=rule.key,
                label=rule.label,
                value=value.value,
                samples=value.samples,
                points=points,
                max_points=rule.max_points,
                counted=counted,
            )
        )
    return PersonScore(person_id, name, role, tuple(metrics))


def accumulate(monthly: Sequence[PersonScore], pooled: Mapping[str, MetricValue]) -> PersonScore:
    """Year-to-date score: points add up month by month, like a championship.

    The values shown next to the points are the pooled year-to-date ones.
    """
    if not monthly:
        raise ValueError("nothing to accumulate")
    first = monthly[0]
    keys = [metric.key for metric in first.metrics]
    for month in monthly:
        if month.person_id != first.person_id or [m.key for m in month.metrics] != keys:
            raise ValueError("monthly scores must belong to one person and one set of rules")
    metrics = []
    for index, base in enumerate(first.metrics):
        months = [month.metrics[index] for month in monthly]
        value = pooled.get(base.key, NO_DATA)
        metrics.append(
            MetricScore(
                key=base.key,
                label=base.label,
                value=value.value,
                samples=value.samples,
                points=sum(item.points for item in months),
                max_points=sum(item.max_points for item in months),
                counted=any(item.counted for item in months),
            )
        )
    return PersonScore(first.person_id, first.name, first.role, tuple(metrics))


@dataclass(frozen=True)
class RankingEntry:
    rank: int
    score: PersonScore


def _tiebreak(person: PersonScore) -> float:
    """Equal points: the higher CSAT goes first."""
    csat = person.metric("csat")
    if csat is None or not csat.counted or csat.value is None:
        return -math.inf
    return csat.value


def rank(scores: Sequence[PersonScore]) -> list[RankingEntry]:
    """Order by points, then CSAT. People still tied share the rank (1, 2, 2, 4)."""
    ordered = sorted(scores, key=lambda person: (-person.points, -_tiebreak(person), person.name))
    entries: list[RankingEntry] = []
    previous: tuple[int, float] | None = None
    current = 0
    for position, person in enumerate(ordered, start=1):
        key = (person.points, _tiebreak(person))
        if key != previous:
            current, previous = position, key
        entries.append(RankingEntry(current, person))
    return entries
