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
    reply_to: str | None = None  # The other person: "Reply" writes to them


def _period(event: BookingCreatedEvent) -> str:
    fmt = '%Y-%m-%d %H:%M'
    return f'{event.start.strftime(fmt)} to {event.end.strftime(fmt)} (UTC)'


def borrower_mail(
    event: BookingCreatedEvent, borrower: Contact, owner: Contact
) -> Mail:
    return Mail(
        to=borrower.email,
        reply_to=owner.email,
        subject='Your booking is confirmed',
        body=(
            f'Hello {borrower.name},\n\n'
            f'Your booking of "{event.resource_name}" is confirmed, '
            f'from {_period(event)}.\n'
            'To arrange the hand-over, reply to this e-mail or write to '
            f'{owner.name} at {owner.email}.\n\n'
            'ShareShelf\n'
        ),
    )


def owner_mail(
    event: BookingCreatedEvent, borrower: Contact, owner: Contact
) -> Mail:
    return Mail(
        to=owner.email,
        reply_to=borrower.email,
        subject='One of your items was booked',
        body=(
            f'Hello {owner.name},\n\n'
            f'{borrower.name} booked your item "{event.resource_name}", '
            f'from {_period(event)}.\n'
            'To arrange the hand-over, reply to this e-mail or write to '
            f'{borrower.name} at {borrower.email}.\n\n'
            'ShareShelf\n'
        ),
    )
