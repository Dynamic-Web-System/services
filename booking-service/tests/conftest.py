from __future__ import annotations

import os


os.environ.setdefault(
    'RABBITMQ_URL', 'amqp://test'
)  # Read when app.consumer is imported
