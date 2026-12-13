from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID


class NotificationLock(Protocol):
    must_send: bool

    async def set_status(self, status: str) -> None: ...


class NotificationRepositoryPort(Protocol):
    def lock(
        self, booking_id: int, kind: str, recipient_id: UUID
    ) -> AbstractAsyncContextManager[NotificationLock]: ...

    async def delete_for_user(self, user_id: UUID) -> int: ...
