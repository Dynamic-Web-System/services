from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.mails import Contact


class UserDirectoryPort(Protocol):
    async def get_contact(self, user_id: UUID) -> Contact: ...
