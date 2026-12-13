from __future__ import annotations

import asyncio
import logging

from collections.abc import Awaitable, Callable
from functools import partial

import aio_pika

from aio_pika.abc import (
    AbstractIncomingMessage,
    AbstractRobustConnection,
)
from pydantic import ValidationError

from app.adapters.env import required_env
from app.adapters.metrics import MESSAGES_PROCESSED
from app.domain import BookingCreatedEvent, UserDeletedEvent
from app.domain.use_cases import ForgetUser, SendBookingNotifications
from app.domain.use_cases.errors import IntegrationFailure, UserNotFound


log = logging.getLogger(__name__)

BOOKING_CREATED_QUEUE = 'booking.created'
USER_DELETED_QUEUE = 'user.deleted'
RETRY_DELAY = 5

Handler = Callable[[bytes], Awaitable[None]]


async def handle_message(
    message: AbstractIncomingMessage,
    handler: Handler,
    retry_delay: float = RETRY_DELAY,
) -> None:
    try:
        await handler(message.body)
    except ValidationError as error:
        log.warning('invalid message dropped: %s body=%r', error, message.body)
        await message.reject(requeue=False)
        result = 'rejected'
    except UserNotFound:
        log.warning('user not found in Keycloak, message dropped')
        await message.reject(requeue=False)
        result = 'rejected'
    except IntegrationFailure:
        log.exception('dependency unavailable, message requeued')
        await asyncio.sleep(retry_delay)
        await message.nack(requeue=True)
        result = 'requeued'
    else:
        await message.ack()
        result = 'acked'
    # With the default exchange, the routing key is the queue name
    MESSAGES_PROCESSED.labels(queue=message.routing_key, result=result).inc()


class RabbitMQConsumer:
    def __init__(
        self,
        send_booking_notifications: SendBookingNotifications,
        forget_user: ForgetUser,
    ) -> None:
        self.url = required_env('RABBITMQ_URL')
        self.send_booking_notifications = send_booking_notifications
        self.forget_user = forget_user
        self._connection: AbstractRobustConnection | None = None

    async def on_booking_created(self, body: bytes) -> None:
        event = BookingCreatedEvent.model_validate_json(body)
        await self.send_booking_notifications.execute(event)

    async def on_user_deleted(self, body: bytes) -> None:
        event = UserDeletedEvent.model_validate_json(body)
        await self.forget_user.execute(event)

    async def start(self) -> None:
        self._connection = await aio_pika.connect_robust(self.url)
        channel = await self._connection.channel()
        await channel.set_qos(prefetch_count=1)

        routes: dict[str, Handler] = {
            BOOKING_CREATED_QUEUE: self.on_booking_created,
            USER_DELETED_QUEUE: self.on_user_deleted,
        }
        for queue_name, handler in routes.items():
            # Same declaration as the producers, or RabbitMQ refuses it
            queue = await channel.declare_queue(queue_name, durable=True)
            await queue.consume(partial(handle_message, handler=handler))
            log.info('waiting for messages on %s', queue_name)

    async def stop(self) -> None:
        if self._connection is not None:
            await self._connection.close()
