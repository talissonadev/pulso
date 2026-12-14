"""Settings read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, cast

Environment = Literal["dev", "production"]
MessengerKind = Literal["console", "evolution", "whatsapp_cloud"]

# Only for local development; production refuses to start with it.
DEV_SECRET = "insecure-dev-secret-do-not-use-in-production"  # noqa: S105
MIN_SECRET_LENGTH = 32


class ConfigError(ValueError):
    """The configuration is unsafe or incomplete."""


@dataclass(frozen=True)
class Settings:
    env: Environment = "dev"
    database_url: str = "sqlite:///pulso.db"
    secret: str = DEV_SECRET
    form_url: str = "https://form.typeform.com/to/EXAMPLE"
    typeform_secret: str | None = None
    rules_path: str | None = None
    messenger: MessengerKind = "console"
    evolution_base_url: str | None = None
    evolution_instance: str | None = None
    evolution_api_key: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_token: str | None = None
    whatsapp_template: str = "pulso_pesquisa"
    whatsapp_language: str = "pt_BR"
    whatsapp_graph_version: str = "v21.0"

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        source = os.environ if environ is None else environ

        def get(name: str) -> str | None:
            value = source.get(name, "").strip()
            return value or None

        environment = get("PULSO_ENV") or "dev"
        if environment not in ("dev", "production"):
            raise ConfigError(f"PULSO_ENV must be 'dev' or 'production', got {environment!r}")
        messenger = get("PULSO_MESSENGER") or "console"
        if messenger not in ("console", "evolution", "whatsapp_cloud"):
            raise ConfigError(f"unknown PULSO_MESSENGER {messenger!r}")
        defaults = cls()
        return cls(
            env=cast(Environment, environment),
            database_url=get("PULSO_DATABASE_URL") or defaults.database_url,
            secret=get("PULSO_SECRET") or defaults.secret,
            form_url=get("PULSO_FORM_URL") or defaults.form_url,
            typeform_secret=get("TYPEFORM_WEBHOOK_SECRET"),
            rules_path=get("PULSO_RULES"),
            messenger=cast(MessengerKind, messenger),
            evolution_base_url=get("EVOLUTION_BASE_URL"),
            evolution_instance=get("EVOLUTION_INSTANCE"),
            evolution_api_key=get("EVOLUTION_API_KEY"),
            whatsapp_phone_number_id=get("WHATSAPP_PHONE_NUMBER_ID"),
            whatsapp_token=get("WHATSAPP_TOKEN"),
            whatsapp_template=get("WHATSAPP_TEMPLATE") or defaults.whatsapp_template,
            whatsapp_language=get("WHATSAPP_LANGUAGE") or defaults.whatsapp_language,
            whatsapp_graph_version=get("WHATSAPP_GRAPH_VERSION") or defaults.whatsapp_graph_version,
        )

    def validate(self) -> None:
        """Fail closed in production: no default secret, no unsigned webhooks."""
        if self.env != "production":
            return
        if self.secret == DEV_SECRET or len(self.secret) < MIN_SECRET_LENGTH:
            raise ConfigError(
                f"PULSO_SECRET needs at least {MIN_SECRET_LENGTH} characters in production"
            )
        if not self.typeform_secret:
            raise ConfigError("TYPEFORM_WEBHOOK_SECRET is required in production")
