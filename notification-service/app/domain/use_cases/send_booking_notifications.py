from __future__ import annotations

import logging

from app.domain.events import BookingCreatedEvent
from app.domain.mails import Contact, Mail, borrower_mail, owner_mail
from app.domain.ports import (
    MailSenderPort,
    NotificationRepositoryPort,
    UserDirectoryPort,
)
from app.domain.use_cases.errors import MailDeliveryFailure


log = logging.getLogger(__name__)


class SendBookingNotifications:
    def __init__(
        self,
        users: UserDirectoryPort,
        repository: NotificationRepositoryPort,
        mailer: MailSenderPort,
    ) -> None:
        self.users = users
        self.repository = repository
        self.mailer = mailer

    async def execute(self, event: BookingCreatedEvent) -> None:
        borrower = await self.users.get_contact(event.borrower_id)
        owner = await self.users.get_contact(event.owner_id)

        await self._notify(
            event,
            'booking_borrower',
            borrower,
            borrower_mail(event, borrower, owner),
        )
        await self._notify(
            event, 'booking_owner', owner, owner_mail(event, borrower, owner)
        )

    async def _notify(
        self,
        event: BookingCreatedEvent,
        kind: str,
        recipient: Contact,
        mail: Mail,
    ) -> None:
        async with self.repository.lock(
            event.booking_id, kind, recipient.user_id
        ) as notification:
            if not notification.must_send:
                log.info('booking %s (%s) already sent', event.booking_id, kind)
                return
            try:
                await self.mailer.send(mail)
            except MailDeliveryFailure:
                log.exception(
                    'could not send %s for booking %s', kind, event.booking_id
                )
                await notification.set_status('failed')
            else:
                await notification.set_status('sent')
