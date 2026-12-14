from __future__ import annotations

import asyncio
import json

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import aio_pika
import pytest

from app.adapters import rabbitmq_adapter
from app.adapters.rabbitmq_adapter import USER_DELETED_QUEUES, RabbitMQAdapter
from app.domain import UserDeletedEvent
from app.domain.use_cases.errors import IntegrationFailure


def fake_channel(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Replaces the RabbitMQ connection; returns the channel to inspect."""
    channel = MagicMock()
    channel.declare_queue = AsyncMock(
        side_effect=lambda name, durable: SimpleNamespace(name=name)
    )
    channel.default_exchange.publish = AsyncMock()
    connection = MagicMock()
    connection.channel = AsyncMock(return_value=channel)
    monkeypatch.setenv('RABBITMQ_URL', 'amqp://test')
    monkeypatch.setattr(
        rabbitmq_adapter.aio_pika,
        'connect_robust',
        AsyncMock(return_value=connection),
    )
    return channel


def test_publishes_to_every_consumer_queue(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    channel = fake_channel(monkeypatch)

    asyncio.run(RabbitMQAdapter().publish_user_deleted(UserDeletedEvent('u1')))

    calls = channel.default_exchange.publish.call_args_list
    assert [c.kwargs['routing_key'] for c in calls] == list(USER_DELETED_QUEUES)
    for c in calls:
        body = json.loads(c.args[0].body)
        assert body == {'event': 'user.deleted', 'user_id': 'u1'}
    for c in channel.declare_queue.call_args_list:
        assert c.kwargs['durable'] is True


def test_broker_down_is_an_integration_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv('RABBITMQ_URL', 'amqp://test')
    monkeypatch.setattr(
        rabbitmq_adapter.aio_pika,
        'connect_robust',
        AsyncMock(side_effect=aio_pika.exceptions.AMQPConnectionError()),
    )

    with pytest.raises(IntegrationFailure):
        asyncio.run(
            RabbitMQAdapter().publish_user_deleted(UserDeletedEvent('u1'))
        )
