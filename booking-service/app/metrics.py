from __future__ import annotations

import os
import time

from collections.abc import Awaitable, Callable
from functools import cache

from fastapi import Request, Response
from prometheus_client import Counter, Histogram, start_http_server


# Read by Prometheus (gitops: infra/monitoring)
REQUESTS = Counter(
    'http_requests',
    'HTTP requests, by method, route and status',
    ['method', 'handler', 'status'],
)
DURATION = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration, by method and route',
    ['method', 'handler'],
)


async def record_metrics(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = time.perf_counter()
    status = 500  # Kept if the route raises
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # Route template (/{id}), not the real URL: one series per route, not per id
        route = request.scope.get('route')
        handler = getattr(route, 'path', 'unmatched')
        if handler != '/healthz':  # Kubernetes probes, not users
            REQUESTS.labels(request.method, handler, str(status)).inc()
            DURATION.labels(request.method, handler).observe(
                time.perf_counter() - start
            )


@cache
def start_metrics_server() -> None:
    # Own port: the Service and the Ingress only forward 8000, so /metrics stays private
    start_http_server(int(os.getenv('METRICS_PORT', '9000')))
