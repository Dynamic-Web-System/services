from __future__ import annotations

from typing import Protocol

from app.domain import UserDeletedEvent


class EventPublisherPort(Protocol):
    async def publish_user_deleted(self, event: UserDeletedEvent) -> None: ...
