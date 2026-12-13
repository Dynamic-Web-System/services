from __future__ import annotations

import logging

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.adapters.metrics import start_metrics_server
from app.wiring import get_consumer, get_repository


logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    await get_repository().create_tables()
    start_metrics_server()
    consumer = get_consumer()
    await consumer.start()
    yield
    await consumer.stop()


app = FastAPI(
    debug=__debug__,
    redoc_url=None,
    lifespan=lifespan,
)


@app.get('/healthz')
def healthz() -> dict[str, str]:
    return {'status': 'ok'}
