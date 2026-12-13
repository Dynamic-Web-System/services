from __future__ import annotations

import os

from functools import cache

from prometheus_client import Counter, start_http_server


# Exposed on /metrics, read by Prometheus (gitops: infra/monitoring)
MESSAGES_PROCESSED = Counter(
    'messages_processed',
    'RabbitMQ messages handled, by queue and result',
    ['queue', 'result'],
)
MAILS_SENT = Counter(
    'mails_sent',
    'E-mails given to the SMTP server, by status',
    ['status'],
)


@cache
def start_metrics_server() -> None:
    # Own port, so /metrics is never served with the app
    start_http_server(int(os.getenv('METRICS_PORT', '9000')))
