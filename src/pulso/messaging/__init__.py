"""WhatsApp adapters behind one port (docs/decisions/0003-messaging-port.md)."""

from __future__ import annotations

from pulso.config import ConfigError, Settings
from pulso.messaging.base import MessagingError, Messenger, SurveyMessage, mask
from pulso.messaging.console import ConsoleMessenger
from pulso.messaging.evolution import EvolutionApiMessenger
from pulso.messaging.whatsapp_cloud import WhatsAppCloudMessenger

__all__ = [
    "ConsoleMessenger",
    "EvolutionApiMessenger",
    "MessagingError",
    "Messenger",
    "SurveyMessage",
    "WhatsAppCloudMessenger",
    "build_messenger",
    "mask",
]


def build_messenger(settings: Settings) -> Messenger:
    """The messenger named by PULSO_MESSENGER, checked for the settings it needs."""
    if settings.messenger == "evolution":
        base_url = settings.evolution_base_url
        instance = settings.evolution_instance
        api_key = settings.evolution_api_key
        if not (base_url and instance and api_key):
            raise ConfigError(
                "PULSO_MESSENGER=evolution needs EVOLUTION_BASE_URL, "
                "EVOLUTION_INSTANCE and EVOLUTION_API_KEY"
            )
        return EvolutionApiMessenger(base_url, instance, api_key)
    if settings.messenger == "whatsapp_cloud":
        phone_number_id = settings.whatsapp_phone_number_id
        token = settings.whatsapp_token
        if not (phone_number_id and token):
            raise ConfigError(
                "PULSO_MESSENGER=whatsapp_cloud needs WHATSAPP_PHONE_NUMBER_ID and WHATSAPP_TOKEN"
            )
        return WhatsAppCloudMessenger(
            phone_number_id,
            token,
            template=settings.whatsapp_template,
            language=settings.whatsapp_language,
            graph_version=settings.whatsapp_graph_version,
        )
    return ConsoleMessenger()
