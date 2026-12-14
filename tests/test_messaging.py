import io
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from pulso.config import ConfigError, Settings
from pulso.messaging import (
    ConsoleMessenger,
    EvolutionApiMessenger,
    MessagingError,
    Messenger,
    SurveyMessage,
    WhatsAppCloudMessenger,
    build_messenger,
    mask,
)

LINK = "https://form.example/x#request=t"
PRIVATE = SurveyMessage("+5500900000002", "Ótica Olhar", "Ótica Olhar", "novembro de 2026", LINK)
GROUP = SurveyMessage("120363000000000001@g.us", "Padaria", "Padaria", "novembro de 2026", LINK)


def client_returning(status: int, body: Any, seen: list[httpx.Request]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json=body)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_mask_hides_all_but_the_last_four() -> None:
    assert mask("+5500900000002") == "**********0002"
    assert mask("123") == "****"


def test_console_prints_a_masked_recipient() -> None:
    stream = io.StringIO()
    assert ConsoleMessenger(stream).send(PRIVATE) == "console-1"
    output = stream.getvalue()
    assert "0002" in output
    assert "+5500900000002" not in output
    assert "novembro de 2026" in output


def test_evolution_reaches_groups_and_numbers() -> None:
    seen: list[httpx.Request] = []
    client = client_returning(201, {"key": {"id": "ABC"}}, seen)
    messenger = EvolutionApiMessenger("https://evo.example/", "cidadela", "key-123", client=client)
    assert messenger.send(GROUP) == "ABC"
    assert messenger.send(PRIVATE) == "ABC"
    to_group, to_number = seen
    assert str(to_group.url) == "https://evo.example/message/sendText/cidadela"
    assert to_group.headers["apikey"] == "key-123"
    assert json.loads(to_group.content) == {"number": GROUP.recipient, "text": GROUP.text}
    assert json.loads(to_number.content)["number"] == "5500900000002"


def test_cloud_api_fills_the_template() -> None:
    seen: list[httpx.Request] = []
    client = client_returning(200, {"messages": [{"id": "wamid.1"}]}, seen)
    messenger = WhatsAppCloudMessenger("123", "tok", template="pulso_pesquisa", client=client)
    assert messenger.send(PRIVATE) == "wamid.1"
    request = seen[0]
    assert str(request.url) == "https://graph.facebook.com/v21.0/123/messages"
    assert request.headers["authorization"] == "Bearer tok"
    body = json.loads(request.content)
    assert body["to"] == "5500900000002"
    assert body["template"]["name"] == "pulso_pesquisa"
    parameters = body["template"]["components"][0]["parameters"]
    assert [item["text"] for item in parameters] == [
        "Ótica Olhar",
        "novembro de 2026",
        "Ótica Olhar",
        LINK,
    ]


def test_cloud_api_cannot_reach_groups() -> None:
    messenger = WhatsAppCloudMessenger("1", "t", template="x", client=client_returning(200, {}, []))
    with pytest.raises(MessagingError, match="groups"):
        messenger.send(GROUP)


@pytest.mark.parametrize(
    "make",
    [
        lambda: EvolutionApiMessenger(
            "https://evo.example", "i", "k", client=client_returning(500, {}, [])
        ),
        lambda: WhatsAppCloudMessenger(
            "1", "t", template="x", client=client_returning(400, {}, [])
        ),
    ],
)
def test_provider_errors_raise(make: Callable[[], Messenger]) -> None:
    with pytest.raises(MessagingError, match="answered"):
        make().send(PRIVATE)


def test_network_errors_raise() -> None:
    def unreachable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    client = httpx.Client(transport=httpx.MockTransport(unreachable))
    with pytest.raises(MessagingError, match="unreachable"):
        EvolutionApiMessenger("https://evo.example", "i", "k", client=client).send(PRIVATE)
    with pytest.raises(MessagingError, match="unreachable"):
        WhatsAppCloudMessenger("1", "t", template="x", client=client).send(PRIVATE)


def test_unexpected_bodies_give_empty_ids() -> None:
    evolution = EvolutionApiMessenger("https://e", "i", "k", client=client_returning(200, [], []))
    cloud = WhatsAppCloudMessenger("1", "t", template="x", client=client_returning(200, {}, []))
    assert evolution.send(PRIVATE) == ""
    assert cloud.send(PRIVATE) == ""


def test_build_messenger_checks_its_settings() -> None:
    assert isinstance(build_messenger(Settings()), ConsoleMessenger)
    with pytest.raises(ConfigError, match="EVOLUTION"):
        build_messenger(Settings(messenger="evolution"))
    with pytest.raises(ConfigError, match="WHATSAPP"):
        build_messenger(Settings(messenger="whatsapp_cloud"))
    evolution = Settings(
        messenger="evolution",
        evolution_base_url="https://e",
        evolution_instance="i",
        evolution_api_key="k",
    )
    assert isinstance(build_messenger(evolution), EvolutionApiMessenger)
    cloud = Settings(messenger="whatsapp_cloud", whatsapp_phone_number_id="1", whatsapp_token="t")
    assert isinstance(build_messenger(cloud), WhatsAppCloudMessenger)
