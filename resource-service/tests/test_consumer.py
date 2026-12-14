from __future__ import annotations

import asyncio

from contextlib import asynccontextmanager
from unittest.mock import MagicMock
from uuid import UUID

import pika.exceptions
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
        except OSError, pika.exceptions.AMQPError:
            self.result = 'requeued' if requeue else 'dropped'
            raise
        self.result = 'acked'


def run(body: bytes) -> FakeMessage:
    message = FakeMessage(body)
    asyncio.run(consumer.handle(message))  # ty: ignore[invalid-argument-type]
    return message


@pytest.fixture
def delete(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    action = MagicMock()
    monkeypatch.setattr(consumer, 'delete_user_resources', action)
    monkeypatch.setattr(consumer, 'RETRY_DELAY_SECONDS', 0)
    return action


def test_user_deleted_deletes_the_resources(delete: MagicMock) -> None:
    message = run(
        b'{"event": "user.deleted", "user_id": "%s"}' % str(USER_ID).encode()
    )

    delete.assert_called_once_with(USER_ID)
    assert message.result == 'acked'


@pytest.mark.parametrize(
    'body',
    [b'not json', b'{"event": "user.deleted"}', b'{"user_id": "x"}', b'[1]'],
)
def test_invalid_message_is_dropped(delete: MagicMock, body: bytes) -> None:
    message = run(body)

    delete.assert_not_called()
    assert message.result == 'dropped'


def test_broker_error_puts_the_message_back(delete: MagicMock) -> None:
    delete.side_effect = pika.exceptions.AMQPConnectionError()

    message = run(b'{"user_id": "%s"}' % str(USER_ID).encode())

    assert message.result == 'requeued'


def test_deletes_then_announces_each_resource(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conn = MagicMock()
    conn.__enter__.return_value.execute.return_value.fetchall.return_value = [
        (4,),
        (7,),
    ]
    monkeypatch.setattr(consumer, 'connect', MagicMock(return_value=conn))
    publish = MagicMock()
    monkeypatch.setattr(consumer, 'publish', publish)

    consumer.delete_user_resources(USER_ID)

    sql, params = conn.__enter__.return_value.execute.call_args.args
    assert sql == 'DELETE FROM resources WHERE owner_id = %s RETURNING id'
    assert params == (USER_ID,)
    assert [c.args[1]['resource_id'] for c in publish.call_args_list] == [4, 7]
