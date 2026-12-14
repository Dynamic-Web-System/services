from __future__ import annotations

import asyncio

from contextlib import asynccontextmanager
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from app import consumer


USER_ID = UUID('0b0b0b0b-0000-4000-8000-000000000001')


class FakeMessage:
    """Records what the consumer does with one RabbitMQ message."""

    def __init__(self, body: bytes) -> None:
        self.body = body
        self.result = ''

    async def reject(self, requeue: bool) -> None:
        self.result = 'requeued' if requeue else 'dropped'

    @asynccontextmanager
    async def process(self, requeue: bool):
        # Like aio_pika: reject on error, then let the error go on
        try:
            yield
        except OSError:
            self.result = 'requeued' if requeue else 'dropped'
            raise
        self.result = 'acked'


def run(body: bytes, action) -> FakeMessage:
    message = FakeMessage(body)
    asyncio.run(consumer.handle(message, consumer.parse_user_id, action))  # ty: ignore[invalid-argument-type]
    return message


def test_user_deleted_deletes_the_bookings() -> None:
    action = MagicMock()

    message = run(
        b'{"event": "user.deleted", "user_id": "%s"}' % str(USER_ID).encode(),
        action,
    )

    action.assert_called_once_with(USER_ID)
    assert message.result == 'acked'


@pytest.mark.parametrize(
    'body',
    [b'not json', b'{"event": "user.deleted"}', b'{"user_id": "nope"}', b'[1]'],
)
def test_invalid_message_is_dropped(body: bytes) -> None:
    action = MagicMock()

    message = run(body, action)

    action.assert_not_called()
    assert message.result == 'dropped'


def test_database_error_puts_the_message_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(consumer, 'RETRY_DELAY_SECONDS', 0)

    message = run(
        b'{"user_id": "%s"}' % str(USER_ID).encode(),
        MagicMock(side_effect=OSError('database down')),
    )

    assert message.result == 'requeued'


def test_delete_user_bookings_sql(monkeypatch: pytest.MonkeyPatch) -> None:
    conn = MagicMock()
    monkeypatch.setattr(consumer, 'connect', MagicMock(return_value=conn))

    consumer.delete_user_bookings(USER_ID)

    sql, params = conn.__enter__.return_value.execute.call_args.args
    assert sql == 'DELETE FROM bookings WHERE user_id = %s'
    assert params == (USER_ID,)
