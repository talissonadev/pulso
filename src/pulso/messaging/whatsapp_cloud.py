"""WhatsApp Business Cloud API, the official one.

Business-initiated messages must use an approved template. This adapter fills a template whose
body has four parameters: client, period, project and link. The official API does not reach
groups; use the Evolution API adapter for those.
"""

from __future__ import annotations

import httpx

from pulso.messaging.base import MessagingError, SurveyMessage


class WhatsAppCloudMessenger:
    def __init__(
        self,
        phone_number_id: str,
        token: str,
        *,
        template: str,
        language: str = "pt_BR",
        graph_version: str = "v21.0",
        client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._url = f"https://graph.facebook.com/{graph_version}/{phone_number_id}/messages"
        self._headers = {"Authorization": f"Bearer {token}"}
        self._template = template
        self._language = language
        self._client = client or httpx.Client(timeout=timeout)

    def send(self, message: SurveyMessage) -> str:
        if message.is_group:
            raise MessagingError("the WhatsApp Cloud API cannot message groups")
        values = (message.client, message.period, message.project, message.link)
        body = {
            "messaging_product": "whatsapp",
            "to": message.recipient.lstrip("+"),
            "type": "template",
            "template": {
                "name": self._template,
                "language": {"code": self._language},
                "components": [
                    {
                        "type": "body",
                        "parameters": [{"type": "text", "text": value} for value in values],
                    }
                ],
            },
        }
        try:
            response = self._client.post(self._url, headers=self._headers, json=body)
        except httpx.HTTPError as exc:
            raise MessagingError(f"WhatsApp Cloud API unreachable ({type(exc).__name__})") from exc
        if response.is_error:
            raise MessagingError(f"WhatsApp Cloud API answered {response.status_code}")
        data = response.json()
        messages = data.get("messages") if isinstance(data, dict) else None
        if isinstance(messages, list) and messages and isinstance(messages[0], dict):
            return str(messages[0].get("id", ""))
        return ""
