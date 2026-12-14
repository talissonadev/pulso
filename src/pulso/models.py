"""Plain records the scoring core works on. Storage maps its rows into these."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pulso.periods import Cycle

Role = Literal["account_manager", "social_media"]
ROLES: tuple[Role, ...] = ("account_manager", "social_media")


@dataclass(frozen=True)
class Person:
    id: int
    name: str
    role: Role


@dataclass(frozen=True)
class FeeChange:
    """From ``effective_on`` on, the account pays ``monthly_fee_cents``."""

    effective_on: date
    monthly_fee_cents: int


@dataclass(frozen=True)
class Account:
    """A client project: who manages it, who runs its social media and what it pays."""

    id: int
    name: str
    client: str
    account_manager_id: int
    social_media_id: int
    monthly_fee_cents: int
    started_on: date
    ended_on: date | None = None
    fee_changes: tuple[FeeChange, ...] = ()

    def is_active_on(self, day: date) -> bool:
        """Active from ``started_on`` until the day before ``ended_on``."""
        return self.started_on <= day and (self.ended_on is None or day < self.ended_on)

    def fee_on(self, day: date) -> int:
        """Monthly fee in cents on ``day``; zero when the account is not active."""
        if not self.is_active_on(day):
            return 0
        fee = self.monthly_fee_cents
        for change in sorted(self.fee_changes, key=lambda item: item.effective_on):
            if change.effective_on > day:
                break
            fee = change.monthly_fee_cents
        return fee

    def owner(self, role: Role) -> int:
        """Who answers for this account in a given role."""
        return self.account_manager_id if role == "account_manager" else self.social_media_id


@dataclass(frozen=True)
class Answer:
    """A survey answer, counted in the cycle the survey asked about, not the day it arrived."""

    account_id: int
    cycle: Cycle
    nps: int
    csat: int
    manager_score: int
    social_media_score: int

    def person_score(self, role: Role) -> int:
        """The rating the client gave to the person in this role."""
        return self.manager_score if role == "account_manager" else self.social_media_score


@dataclass(frozen=True)
class Activity:
    """Monthly operational numbers for one person, imported from the task and CRM tools."""

    person_id: int
    cycle: Cycle
    tasks_due: int = 0
    tasks_on_time: int = 0
    renewals_due: int = 0
    renewals_won: int = 0
    sales: int = 0


@dataclass(frozen=True)
class Dataset:
    """Everything the scoring core needs, loaded once."""

    people: tuple[Person, ...]
    accounts: tuple[Account, ...]
    answers: tuple[Answer, ...] = ()
    activities: tuple[Activity, ...] = ()
    surveys_sent: Mapping[Cycle, int] = field(default_factory=dict)

    def people_with_role(self, role: Role) -> list[Person]:
        return [person for person in self.people if person.role == role]
