from __future__ import annotations

import logging

from app.domain.events import UserDeletedEvent
from app.domain.ports import NotificationRepositoryPort


log = logging.getLogger(__name__)


class ForgetUser:
    def __init__(self, repository: NotificationRepositoryPort) -> None:
        self.repository = repository

    async def execute(self, event: UserDeletedEvent) -> None:
        deleted = await self.repository.delete_for_user(event.user_id)
        log.info('user.deleted: removed %d notification(s)', deleted)
