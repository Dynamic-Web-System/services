from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.domain.events import BookingCreatedEvent


@dataclass(frozen=True)
class Contact:
    user_id: UUID
    email: str
    name: str


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    body: str


def _period(event: BookingCreatedEvent) -> str:
    fmt = '%Y-%m-%d %H:%M'
    return f'{event.start.strftime(fmt)} to {event.end.strftime(fmt)} (UTC)'


def borrower_mail(
    event: BookingCreatedEvent, borrower: Contact, owner: Contact
) -> Mail:
    return Mail(
        to=borrower.email,
        subject='Your booking is confirmed',
        body=(
            f'Hello {borrower.name},\n\n'
            f'Your booking of "{event.resource_name}" is confirmed, '
            f'from {_period(event)}.\n'
            f'Owner: {owner.name}.\n\n'
            'ShareShelf\n'
        ),
    )


def owner_mail(
    event: BookingCreatedEvent, borrower: Contact, owner: Contact
) -> Mail:
    return Mail(
        to=owner.email,
        subject='One of your items was booked',
        body=(
            f'Hello {owner.name},\n\n'
            f'{borrower.name} booked your item "{event.resource_name}", '
            f'from {_period(event)}.\n\n'
            'ShareShelf\n'
        ),
    )
