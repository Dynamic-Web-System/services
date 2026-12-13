from __future__ import annotations

from app.domain import UserDeletedEvent
from app.domain.ports import EventPublisherPort, UserPort


class DeleteUser:
    def __init__(
        self,
        user_port: UserPort,
        publisher: EventPublisherPort,
    ) -> None:
        self.user_port = user_port
        self.publisher = publisher

    async def execute(self, user_id: str) -> None:
        if not user_id.strip():
            raise ValueError('user_id cannot be empty')
        await self.user_port.delete_user(user_id)
        await self.publisher.publish_user_deleted(
            UserDeletedEvent(
                user_id=user_id,
            )
        )
