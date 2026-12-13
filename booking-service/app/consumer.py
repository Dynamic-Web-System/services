from __future__ import annotations

import asyncio
import json
import logging
import os

import aio_pika

from app.db import connect


log = logging.getLogger(__name__)

RABITMQ = os.environ['RABBITMQ_URL']
RESOURCE_DELETED_QUEUE = 'resource.deleted'


def cancel_resource_bookings(resource_id: int) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE bookings SET status = 'cancelled'"
            " WHERE resource_id = %s AND status = 'active'",
            (resource_id,),
        )


async def consume() -> None:
    connection = await aio_pika.connect_robust(RABITMQ)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=1)
    queue = await channel.declare_queue(RESOURCE_DELETED_QUEUE, durable=True)

    async with queue.iterator() as messages:
        async for message in messages:
            try:
                resource_id = int(json.loads(message.body)['resource_id'])
            except ValueError, KeyError, TypeError:
                log.warning('invalid message dropped: %r', message.body)
                await message.reject(requeue=False)
                continue
            async with message.process(requeue=True):
                await asyncio.to_thread(cancel_resource_bookings, resource_id)
