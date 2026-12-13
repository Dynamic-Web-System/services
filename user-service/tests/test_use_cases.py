from __future__ import annotations

import asyncio

from app.domain import UserDeletedEvent
from app.domain.use_cases import DeleteUser


class FakeUserPort:
    def __init__(self) -> None:
        self.deleted_user_id: str | None = None

    async def delete_user(self, user_id: str) -> None:
        self.deleted_user_id = user_id


class FakeEventPublisher:
    def __init__(self) -> None:
        self.published_event: UserDeletedEvent | None = None

    async def publish_user_deleted(self, event: UserDeletedEvent) -> None:
        self.published_event = event


def test_delete_user_uses_ports_to_resolve_delete_and_publish() -> None:
    user_port = FakeUserPort()
    publisher = FakeEventPublisher()
    use_case = DeleteUser(user_port, publisher)

    asyncio.run(use_case.execute('user-123'))

    assert user_port.deleted_user_id == 'user-123'
    assert publisher.published_event == UserDeletedEvent(user_id='user-123')
