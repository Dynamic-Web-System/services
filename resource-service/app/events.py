from __future__ import annotations

import json
import os

import pika


RABITMQ = os.environ['RABBITMQ_URL']


def publish(queue: str, body: dict) -> None:
    url = RABITMQ
    with pika.BlockingConnection(pika.URLParameters(url)) as connection:
        channel = connection.channel()
        channel.queue_declare(queue=queue, durable=True)
        channel.basic_publish(
            exchange='',
            routing_key=queue,
            body=json.dumps(body),
            properties=pika.BasicProperties(
                content_type='application/json',
                delivery_mode=pika.DeliveryMode.Persistent,
            ),
        )
