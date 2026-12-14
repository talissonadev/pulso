import pytest

from pulso.config import ConfigError, Settings


def test_defaults_are_safe_for_development() -> None:
    settings = Settings.from_env({})
    assert settings.env == "dev"
    assert settings.messenger == "console"
    assert settings.typeform_secret is None
    settings.validate()


def test_reads_the_environment() -> None:
    settings = Settings.from_env(
        {
            "PULSO_ENV": "production",
            "PULSO_SECRET": "x" * 40,
            "TYPEFORM_WEBHOOK_SECRET": "hook",
            "PULSO_MESSENGER": "evolution",
            "PULSO_DATABASE_URL": "sqlite:///x.db",
            "WHATSAPP_GRAPH_VERSION": "v22.0",
            "PULSO_RULES": "   ",
        }
    )
    assert settings.env == "production"
    assert settings.messenger == "evolution"
    assert settings.database_url == "sqlite:///x.db"
    assert settings.whatsapp_graph_version == "v22.0"
    assert settings.rules_path is None
    settings.validate()


@pytest.mark.parametrize(
    ("environ", "message"),
    [({"PULSO_ENV": "staging"}, "PULSO_ENV"), ({"PULSO_MESSENGER": "telegram"}, "PULSO_MESSENGER")],
)
def test_unknown_values_are_rejected(environ: dict[str, str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        Settings.from_env(environ)


@pytest.mark.parametrize(
    ("environ", "message"),
    [
        ({"PULSO_ENV": "production"}, "PULSO_SECRET"),
        ({"PULSO_ENV": "production", "PULSO_SECRET": "short"}, "PULSO_SECRET"),
        ({"PULSO_ENV": "production", "PULSO_SECRET": "x" * 40}, "TYPEFORM_WEBHOOK_SECRET"),
    ],
)
def test_production_fails_closed(environ: dict[str, str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        Settings.from_env(environ).validate()
