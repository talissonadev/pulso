"""Development messenger: prints the messages instead of sending them."""

from __future__ import annotations

import sys
from typing import TextIO

from pulso.messaging.base import SurveyMessage, mask


class ConsoleMessenger:
    def __init__(self, stream: TextIO | None = None) -> None:
        self._stream = stream or sys.stdout
        self._count = 0

    def send(self, message: SurveyMessage) -> str:
        self._count += 1
        self._stream.write(f"-> {mask(message.recipient)}\n{message.text}\n\n")
        return f"console-{self._count}"
