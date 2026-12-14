from __future__ import annotations

import asyncio
import json
import logging
import os

from collections.abc import Callable
from typing import Any
from uuid import UUID

import aio_pika
import psycopg

from aio_pika.abc import AbstractChannel, AbstractIncomingMessage

from app.db import connect


log = logging.getLogger(__name__)

RABITMQ = os.environ['RABBITMQ_URL']
RESOURCE_DELETED_QUEUE = 'resource.deleted'
USER_DELETED_QUEUE = 'booking.user.deleted' 
RETRY_DELAY_SECONDS = 5  # Pause after a database error before the next message


def cancel_resource_bookings(resource_id: int) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE bookings SET status = 'cancelled'"
            " WHERE resource_id = %s AND status = 'active'",
            (resource_id,),
        )


def delete_user_bookings(user_id: UUID) -> None:
    """Right to erasure: a deleted account leaves no booking behind."""
    with connect() as conn:
        conn.execute('DELETE FROM bookings WHERE user_id = %s', (user_id,))


def parse_resource_id(body: dict) -> int:
    return int(body['resource_id'])


def parse_user_id(body: dict) -> UUID:
    return UUID(str(body['user_id']))


async def handle(
    message: AbstractIncomingMessage,
    parse: Callable[[dict], Any],
    action: Callable[[Any], None],
) -> None:
    """Invalid message: dropped. Database error: put back in the queue, and go on listening."""
    try:
        value = parse(json.loads(message.body))
    except ValueError, KeyError, TypeError:
        log.warning('invalid message dropped: %r', message.body)
        await message.reject(requeue=False)
        return
    try:
        async with message.process(requeue=True):
            await asyncio.to_thread(action, value)
    except psycopg.Error, OSError:
        # process() has put the message back but re-raises: without this
        # except, the error would stop the listening loop for good
        log.exception('message put back in the queue')
        await asyncio.sleep(RETRY_DELAY_SECONDS)


async def listen(
    channel: AbstractChannel,
    queue_name: str,
    parse: Callable[[dict], Any],
    action: Callable[[Any], None],
) -> None:
    queue = await channel.declare_queue(queue_name, durable=True)
    async with queue.iterator() as messages:
        async for message in messages:
            await handle(message, parse, action)


async def consume() -> None:
    connection = await aio_pika.connect_robust(RABITMQ)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=1)
    await asyncio.gather(
        listen(
            channel,
            RESOURCE_DELETED_QUEUE,
            parse_resource_id,
            cancel_resource_bookings,
        ),
        listen(
            channel, USER_DELETED_QUEUE, parse_user_id, delete_user_bookings
        ),
    )
