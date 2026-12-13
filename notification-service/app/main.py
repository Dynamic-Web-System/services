from __future__ import annotations

import logging

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.wiring import get_consumer, get_repository


logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    await get_repository().create_tables()
    consumer = get_consumer()
    await consumer.start()
    yield
    await consumer.stop()


app = FastAPI(
    debug=__debug__,
    openapi_url='/openapi.json' if __debug__ else None,
    redoc_url=None,
    lifespan=lifespan,
)


@app.get('/healthz')
def healthz() -> dict[str, str]:
    return {'status': 'ok'}
