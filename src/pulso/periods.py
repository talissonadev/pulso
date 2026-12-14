"""Monthly cycles ("2026-11") and year-to-date windows."""

from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date

_CYCLE = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")

MONTHS_PT = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)


@dataclass(frozen=True, order=True)
class Cycle:
    """A calendar month: the unit of every survey round and every ranking."""

    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise ValueError(f"month must be between 1 and 12, got {self.month}")
        if not 1970 <= self.year <= 9999:
            raise ValueError(f"year out of range: {self.year}")

    @classmethod
    def parse(cls, text: str) -> Cycle:
        """Parse ``YYYY-MM``."""
        match = _CYCLE.fullmatch(text.strip())
        if match is None:
            raise ValueError(f"invalid cycle {text!r}, expected YYYY-MM")
        return cls(int(match.group(1)), int(match.group(2)))

    @classmethod
    def containing(cls, day: date) -> Cycle:
        return cls(day.year, day.month)

    @property
    def first_day(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def last_day(self) -> date:
        return date(self.year, self.month, calendar.monthrange(self.year, self.month)[1])

    def next(self) -> Cycle:
        if self.month == 12:
            return Cycle(self.year + 1, 1)
        return Cycle(self.year, self.month + 1)

    def previous(self) -> Cycle:
        if self.month == 1:
            return Cycle(self.year - 1, 12)
        return Cycle(self.year, self.month - 1)

    def year_to_date(self) -> list[Cycle]:
        """January through this cycle, inclusive."""
        return [Cycle(self.year, month) for month in range(1, self.month + 1)]

    def label_pt(self) -> str:
        """``novembro de 2026``: how the month reads in a message to the client."""
        return f"{MONTHS_PT[self.month - 1]} de {self.year}"

    def __str__(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"
