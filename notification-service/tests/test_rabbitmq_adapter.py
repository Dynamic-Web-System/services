from __future__ import annotations

import asyncio

from unittest.mock import AsyncMock, MagicMock

import pytest

from prometheus_client import REGISTRY

from app.adapters.rabbitmq_adapter import RabbitMQConsumer, handle_message
from app.domain import BookingCreatedEvent, UserDeletedEvent
from app.domain.use_cases.errors import IntegrationFailure, UserNotFound
from tests.fakes import booking_created, encode, user_deleted


def _message(body: bytes = b'{}') -> MagicMock:
    message = MagicMock()
    message.body = body
    message.routing_key = 'booking.created'
    message.ack = AsyncMock()
    message.nack = AsyncMock()
    message.reject = AsyncMock()
    return message


def _failing(error: Exception):
    async def handler(_body: bytes) -> None:
        raise error

    return handler


async def _ok(_body: bytes) -> None:
    return None


def _processed(result: str) -> float:
    labels = {'queue': 'booking.created', 'result': result}
    return REGISTRY.get_sample_value('messages_processed_total', labels) or 0


def test_handled_message_is_acked() -> None:
    message = _message()
    before = _processed('acked')

    asyncio.run(handle_message(message, _ok))

    message.ack.assert_awaited_once()
    message.reject.assert_not_awaited()
    assert _processed('acked') == before + 1


def test_invalid_message_is_dropped() -> None:
    message = _message(b'not json')
    consumer = _consumer(MagicMock(), MagicMock())

    asyncio.run(handle_message(message, consumer.on_booking_created))

    message.reject.assert_awaited_once_with(requeue=False)
    message.ack.assert_not_awaited()


def test_unknown_user_is_dropped() -> None:
    message = _message()
    before = _processed('rejected')

    asyncio.run(handle_message(message, _failing(UserNotFound('x'))))

    message.reject.assert_awaited_once_with(requeue=False)
    assert _processed('rejected') == before + 1


def test_dependency_down_requeues_message() -> None:
    message = _message()

    asyncio.run(
        handle_message(
            message, _failing(IntegrationFailure('db down')), retry_delay=0
        )
    )

    message.nack.assert_awaited_once_with(requeue=True)


def _consumer(send: MagicMock, forget: MagicMock) -> RabbitMQConsumer:
    return RabbitMQConsumer(send_booking_notifications=send, forget_user=forget)


@pytest.fixture(autouse=True)
def _rabbitmq_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('RABBITMQ_URL', 'amqp://guest:guest@localhost/')


def test_booking_created_is_parsed_and_dispatched() -> None:
    send = MagicMock()
    send.execute = AsyncMock()
    consumer = _consumer(send, MagicMock())

    asyncio.run(consumer.on_booking_created(encode(booking_created())))

    event = send.execute.call_args.args[0]
    assert isinstance(event, BookingCreatedEvent)


def test_user_deleted_is_parsed_and_dispatched() -> None:
    forget = MagicMock()
    forget.execute = AsyncMock()
    consumer = _consumer(MagicMock(), forget)

    asyncio.run(consumer.on_user_deleted(encode(user_deleted())))

    assert isinstance(forget.execute.call_args.args[0], UserDeletedEvent)
