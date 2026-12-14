"""Deterministic sample data for Cidadela, a fictional marketing agency.

Everything here is invented. Phone numbers use the area code 00, which does not exist in
Brazil, and group ids are made up, so a misconfigured dispatch can never reach a real person.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy.orm import Session

from pulso.periods import Cycle
from pulso.storage.tables import (
    ActivityRow,
    ClientRow,
    FeeChangeRow,
    PersonRow,
    ProjectRow,
    SurveyRequestRow,
    SurveyResponseRow,
)

COMPANY = "Cidadela"

ACCOUNT_MANAGERS = ("Ana R.", "Bruno M.", "Carla S.", "Diego A.", "Elisa F.", "Felipe T.")
SOCIAL_MEDIA = ("Gabriela N.", "Heitor L.", "Isabela C.", "João P.", "Larissa V.")
CLIENTS = (
    "Padaria Grão Dourado",
    "Clínica Sorriso Pleno",
    "Academia Movimento",
    "Escola de Idiomas Ponte",
    "Imobiliária Chave Certa",
    "Pet Shop Quatro Patas",
    "Ótica Olhar Atento",
    "Estúdio Pilates Eixo",
    "Contabilidade Prisma",
    "Restaurante Sabor da Serra",
    "Salão Belle Arte",
    "Casa & Cor Móveis",
    "Cafeteria Moenda",
    "Clínica Veterinária Amigo Fiel",
    "Floricultura Jardim Secreto",
    "Barbearia Navalha",
    "Livraria Página Virada",
    "Doceria Açúcar Fino",
    "Advocacia Lume",
    "Fotografia Foco Certo",
    "Hamburgueria Brasa",
    "Escola Infantil Pequeno Saber",
    "Odontologia Riso",
    "Loja de Tênis Passo",
    "Consultório Nutri Vida",
    "Pousada Vento Sul",
    "Escola de Surf Onda Alta",
    "Estética Pele Viva",
    "Papelaria Traço",
    "Mercearia do Bairro",
    "Cervejaria Lúpulo",
    "Studio de Dança Compasso",
    "Clínica Fisio Mover",
    "Joalheria Brilho",
    "Lavanderia Bolha",
    "Escola de Música Acorde",
)
FEEDBACK = {
    5: (
        "Equipe muito atenciosa, os resultados apareceram.",
        "Comunicação rápida e conteúdo de qualidade.",
        "Melhor mês até agora!",
    ),
    4: (
        "Bom trabalho, só gostaria dos relatórios mais cedo.",
        "Gostamos das artes, dá para ousar mais.",
    ),
    3: ("Ok, mas demorou para aprovar as peças.", "Resultados medianos este mês."),
    2: ("Faltou retorno nas mensagens.", "Esperávamos mais contatos de clientes."),
    1: ("Ficamos sem publicações por uma semana.",),
}


@dataclass(frozen=True)
class SeedSummary:
    people: int
    projects: int
    requests: int
    responses: int


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _scale(rng: random.Random, quality: float, low: int, high: int, spread: float) -> int:
    """A score on ``low..high`` that leans toward the top as ``quality`` approaches 1."""
    return round(_clamp(rng.gauss(low + (high - low) * quality, spread), low, high))


def _active_on(project: ProjectRow, day: date) -> bool:
    return project.started_on <= day and (project.ended_on is None or day < project.ended_on)


def seed(session: Session, *, year: int = 2026, months: int = 11, seed: int = 7) -> SeedSummary:
    """Fill an empty database with a year of fictional surveys, activity and revenue."""
    if not 1 <= months <= 12:
        raise ValueError("months must be between 1 and 12")
    rng = random.Random(seed)

    people = [PersonRow(name=name, role="account_manager") for name in ACCOUNT_MANAGERS]
    people += [PersonRow(name=name, role="social_media") for name in SOCIAL_MEDIA]
    session.add_all(people)
    session.flush()
    quality = {person.id: rng.uniform(0.68, 0.97) for person in people}
    managers = [person for person in people if person.role == "account_manager"]
    socials = [person for person in people if person.role == "social_media"]

    projects = []
    for index, name in enumerate(CLIENTS):
        group = f"120363000000{index:06d}@g.us" if rng.random() < 0.5 else None
        client = ClientRow(name=name, whatsapp=f"+55009{index:08d}", whatsapp_group=group)
        if rng.random() < 0.72:
            started = date(year - 1, rng.randint(1, 12), rng.randint(1, 28))
        else:
            started = date(year, rng.randint(1, months), rng.randint(1, 28))
        projects.append(
            ProjectRow(
                client=client,
                name=name,
                account_manager_id=managers[index % len(managers)].id,
                social_media_id=socials[rng.randrange(len(socials))].id,
                monthly_fee_cents=rng.randrange(1500, 6001, 100) * 100,
                started_on=started,
            )
        )
    session.add_all(projects)
    session.flush()

    fees = {project.id: project.monthly_fee_cents for project in projects}
    requests = responses = 0
    for month in range(1, months + 1):
        cycle = Cycle(year, month)
        for project in projects:  # churn and price changes, for accounts already running
            if project.ended_on is not None or project.started_on >= cycle.first_day:
                continue
            if rng.random() < 0.006 + 0.03 * (1 - quality[project.account_manager_id]):
                project.ended_on = date(year, month, rng.randint(2, 28))
                continue
            roll = rng.random()
            if roll >= 0.07:
                continue
            factor = rng.uniform(1.1, 1.3) if roll < 0.05 else rng.uniform(0.8, 0.9)
            fees[project.id] = round(fees[project.id] * factor / 10_000) * 10_000
            session.add(
                FeeChangeRow(
                    project_id=project.id,
                    effective_on=date(year, month, rng.randint(1, 28)),
                    monthly_fee_cents=fees[project.id],
                )
            )

        sent_at = datetime.combine(cycle.next().first_day, time(9), tzinfo=UTC)
        for project in projects:  # one survey per account still active when the month closes
            if not _active_on(project, cycle.last_day):
                continue
            request = SurveyRequestRow(
                project_id=project.id,
                cycle=str(cycle),
                channel="group" if project.client.whatsapp_group else "private",
                status="sent",
                sent_at=sent_at,
            )
            session.add(request)
            requests += 1
            manager_q = quality[project.account_manager_id]
            social_q = quality[project.social_media_id]
            if rng.random() > 0.5 + 0.35 * social_q:
                continue
            session.flush()
            both = (manager_q + social_q) / 2
            csat = _scale(rng, both, 1, 5, 0.7)
            session.add(
                SurveyResponseRow(
                    request_id=request.id,
                    external_id=f"seed-{request.id}",
                    nps=_scale(rng, 0.25 + 0.75 * both, 0, 10, 1.5),
                    csat=csat,
                    manager_score=_scale(rng, manager_q, 1, 5, 0.8),
                    social_media_score=_scale(rng, social_q, 1, 5, 0.8),
                    feedback=rng.choice(FEEDBACK[csat]) if rng.random() < 0.5 else None,
                    answered_at=sent_at
                    + timedelta(days=rng.randint(0, 9), hours=rng.randint(0, 9)),
                )
            )
            request.status = "answered"
            responses += 1

        for person in people:
            person_q = quality[person.id]
            due = rng.randint(18, 40)
            renewals_due = rng.randint(0, 3)
            attempts = 4 if person.role == "account_manager" else 2
            session.add(
                ActivityRow(
                    person_id=person.id,
                    cycle=str(cycle),
                    tasks_due=due,
                    tasks_on_time=round(
                        due * _clamp(rng.gauss(0.62 + 0.35 * person_q, 0.06), 0, 1)
                    ),
                    renewals_due=renewals_due,
                    renewals_won=sum(
                        rng.random() < 0.5 + 0.45 * person_q for _ in range(renewals_due)
                    ),
                    sales=sum(rng.random() < 0.15 + 0.3 * person_q for _ in range(attempts)),
                )
            )
    session.commit()
    return SeedSummary(len(people), len(projects), requests, responses)
