from __future__ import annotations

import json
import os

import aio_pika

from app.domain import UserDeletedEvent
from app.domain.use_cases.errors import IntegrationFailure


# One queue per service that reacts to a user deletion: each one gets its own
# copy (several consumers on ONE queue would share the messages instead)
USER_DELETED_QUEUES = (
    'user.deleted',  # notification-service
    'booking.user.deleted',  # booking-service
    'resource.user.deleted',  # resource-service
)


class RabbitMQAdapter:
    async def publish_user_deleted(self, event: UserDeletedEvent) -> None:
        rabbitmq_url = os.getenv('RABBITMQ_URL')
        if not rabbitmq_url:
            raise RuntimeError('RABBITMQ_URL must be configured')

        try:
            connection = await aio_pika.connect_robust(rabbitmq_url)
            async with connection:
                channel = await connection.channel()
                message = aio_pika.Message(
                    body=json.dumps(
                        {'event': 'user.deleted', 'user_id': event.user_id}
                    ).encode(),
                    content_type='application/json',
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                )
                for name in USER_DELETED_QUEUES:
                    queue = await channel.declare_queue(name, durable=True)
                    await channel.default_exchange.publish(
                        message, routing_key=queue.name
                    )
        except (aio_pika.AMQPException, OSError) as error:
            raise IntegrationFailure(
                'Could not publish user deletion event'
            ) from error
