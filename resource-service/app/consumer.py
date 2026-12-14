from __future__ import annotations

import asyncio
import json
import logging
import os

from uuid import UUID

import aio_pika
import pika.exceptions
import psycopg

from aio_pika.abc import AbstractIncomingMessage

from app.db import connect
from app.events import publish


log = logging.getLogger(__name__)

RABITMQ = os.environ['RABBITMQ_URL']
USER_DELETED_QUEUE = 'resource.user.deleted' 
RETRY_DELAY_SECONDS = 5  # Pause after an error before the next message


def delete_user_resources(user_id: UUID) -> None:
    """Right to erasure: deletes the items of a deleted account.

    booking-service then cancels the bookings of these items (resource.deleted).
    """
    with connect() as conn:
        rows = conn.execute(
            'DELETE FROM resources WHERE owner_id = %s RETURNING id',
            (user_id,),
        ).fetchall()
        # Published before the commit (end of the "with"): if publishing fails, nothing is deleted and the message comes back later
        for (resource_id,) in rows:
            publish(
                'resource.deleted',
                {'event': 'resource.deleted', 'resource_id': resource_id},
            )


async def handle(message: AbstractIncomingMessage) -> None:
    """Invalid message: dropped. Error: put back in the queue, and go on listening."""
    try:
        user_id = UUID(str(json.loads(message.body)['user_id']))
    except ValueError, KeyError, TypeError:
        log.warning('invalid message dropped: %r', message.body)
        await message.reject(requeue=False)
        return
    try:
        async with message.process(requeue=True):
            await asyncio.to_thread(delete_user_resources, user_id)
    except psycopg.Error, pika.exceptions.AMQPError, OSError:
        # process() has put the message back but re-raises: without this
        # except, the error would stop the listening loop for good
        log.exception('message put back in the queue')
        await asyncio.sleep(RETRY_DELAY_SECONDS)


async def consume() -> None:
    connection = await aio_pika.connect_robust(RABITMQ)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=1)
    queue = await channel.declare_queue(USER_DELETED_QUEUE, durable=True)
    async with queue.iterator() as messages:
        async for message in messages:
            await handle(message)
