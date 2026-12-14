"""Evolution API: an open-source WhatsApp gateway that reaches groups as well as private chats.

Targets the v2 ``/message/sendText/{instance}`` endpoint. Check your gateway's version: the
payload is the only part that changes between versions.
"""

from __future__ import annotations

import httpx

from pulso.messaging.base import MessagingError, SurveyMessage


class EvolutionApiMessenger:
    def __init__(
        self,
        base_url: str,
        instance: str,
        api_key: str,
        *,
        client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/message/sendText/{instance}"
        self._headers = {"apikey": api_key}
        self._client = client or httpx.Client(timeout=timeout)

    def send(self, message: SurveyMessage) -> str:
        number = message.recipient if message.is_group else message.recipient.lstrip("+")
        try:
            response = self._client.post(
                self._url, headers=self._headers, json={"number": number, "text": message.text}
            )
        except httpx.HTTPError as exc:
            raise MessagingError(f"Evolution API unreachable ({type(exc).__name__})") from exc
        if response.is_error:
            raise MessagingError(f"Evolution API answered {response.status_code}")
        data = response.json()
        key = data.get("key") if isinstance(data, dict) else None
        return str(key.get("id", "")) if isinstance(key, dict) else ""
