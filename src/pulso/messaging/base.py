"""The messaging port: one survey message out, one provider message id back."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

TEMPLATE = (
    "Olá, {client}! Como foi {period} com a gente no projeto {project}? "
    "Sua avaliação leva 1 minuto e ajuda o time a melhorar: {link}"
)


class MessagingError(RuntimeError):
    """The provider refused or failed to deliver the message."""


@dataclass(frozen=True)
class SurveyMessage:
    recipient: str  # E.164 phone number, or a WhatsApp group id ending in @g.us
    client: str
    project: str
    period: str
    link: str

    @property
    def is_group(self) -> bool:
        return self.recipient.endswith("@g.us")

    @property
    def text(self) -> str:
        return TEMPLATE.format(
            client=self.client, period=self.period, project=self.project, link=self.link
        )


class Messenger(Protocol):
    def send(self, message: SurveyMessage) -> str:
        """Deliver the message and return the provider's message id."""
        ...


def mask(recipient: str) -> str:
    """Keep phone numbers out of logs: only the last four characters stay visible."""
    if len(recipient) <= 4:
        return "****"
    return "*" * (len(recipient) - 4) + recipient[-4:]
