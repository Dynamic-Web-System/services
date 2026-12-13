from __future__ import annotations

from app.domain.events import BookingCreatedEvent, UserDeletedEvent
from app.domain.mails import Contact, Mail


__all__ = ['BookingCreatedEvent', 'Contact', 'Mail', 'UserDeletedEvent']
