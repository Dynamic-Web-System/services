from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from pydantic import AwareDatetime, BaseModel

from app.db import connect, create_tables


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    create_tables()  # Before the first request: tables exist before /healthz is OK
    yield


class ResourceOut(BaseModel):
    """One resource, as the API sends it."""

    id: int
    name: str
    description: str
    available_from: AwareDatetime
    available_until: AwareDatetime


app = FastAPI(
    lifespan=lifespan,
    debug=__debug__,
    openapi_url='/openapi.json' if __debug__ else None,
    redoc_url=None,
)


def to_resource(row: tuple) -> ResourceOut:
    """Builds a ResourceOut from one row, in the order the SELECTs list the columns."""
    return ResourceOut(
        id=row[0],
        name=row[1],
        description=row[2],
        available_from=row[3],
        available_until=row[4],
    )


@app.get('/healthz')
def healthz():
    """Used by the Kubernetes probes: keep it above /{resource_id}."""
    return {'status': 'ok'}


@app.get('/')
def list_resources() -> list[ResourceOut]:
    """All resources, soonest available first."""
    with connect() as conn:
        rows = conn.execute(
            'SELECT id, name, description, available_from, available_until'
            ' FROM resources'
            ' ORDER BY available_from'
        ).fetchall()
    return [to_resource(row) for row in rows]


@app.get('/{resource_id}')
def get_resource(resource_id: int) -> ResourceOut:
    """One resource, or 404 if there is none with this id."""
    with connect() as conn:
        row = conn.execute(
            'SELECT id, name, description, available_from, available_until'
            ' FROM resources'
            ' WHERE id = %s',
            (resource_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Resource not found',
        )
    return to_resource(row)
