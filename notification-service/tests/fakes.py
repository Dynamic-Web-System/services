from __future__ import annotations

import json

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from app.domain import Contact, Mail
from app.domain.use_cases.errors import UserNotFound


BORROWER_ID = UUID('11111111-1111-1111-1111-111111111111')
OWNER_ID = UUID('22222222-2222-2222-2222-222222222222')


def booking_created(**overrides: Any) -> dict[str, Any]:
    event: dict[str, Any] = {
        'event': 'booking.created',
        'booking_id': 42,
        'resource_id': 7,
        'resource_name': 'TI-83 calculator',
        'start': '2026-12-15T09:00:00Z',
        'end': '2026-12-20T18:00:00Z',
        'borrower_id': str(BORROWER_ID),
        'owner_id': str(OWNER_ID),
    }
    event.update(overrides)
    return event


def user_deleted(user_id: UUID = BORROWER_ID) -> dict[str, Any]:
    return {'event': 'user.deleted', 'user_id': str(user_id)}


def encode(event: dict[str, Any]) -> bytes:
    return json.dumps(event).encode()


class FakeUserDirectory:
    def __init__(self) -> None:
        self.contacts = {
            BORROWER_ID: Contact(BORROWER_ID, 'alice@example.com', 'Alice'),
            OWNER_ID: Contact(OWNER_ID, 'bob@example.com', 'Bob'),
        }

    async def get_contact(self, user_id: UUID) -> Contact:
        if user_id not in self.contacts:
            raise UserNotFound(str(user_id))
        return self.contacts[user_id]


class FakeLock:
    def __init__(self, row: dict[str, Any]) -> None:
        self._row = row
        self.must_send = row['status'] != 'sent'

    async def set_status(self, status: str) -> None:
        self._row['status'] = status


class FakeRepository:
    def __init__(self) -> None:
        self.rows: dict[tuple[int, str], dict[str, Any]] = {}

    @asynccontextmanager
    async def lock(
        self, booking_id: int, kind: str, recipient_id: UUID
    ) -> AsyncGenerator[FakeLock]:
        row = self.rows.setdefault(
            (booking_id, kind),
            {'recipient_id': recipient_id, 'status': 'pending'},
        )
        yield FakeLock(row)

    async def delete_for_user(self, user_id: UUID) -> int:
        keys = [k for k, v in self.rows.items() if v['recipient_id'] == user_id]
        for key in keys:
            del self.rows[key]
        return len(keys)


class FakeMailer:
    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[Mail] = []
        self.error = error

    async def send(self, mail: Mail) -> None:
        if self.error is not None:
            raise self.error
        self.sent.append(mail)
