from __future__ import annotations

from typing import Protocol

from app.domain.mails import Mail


class MailSenderPort(Protocol):
    async def send(self, mail: Mail) -> None: ...
