from __future__ import annotations

import asyncio
import os

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import AwareDatetime, BaseModel, Field, model_validator

from app.auth import get_current_user, is_admin
from app.consumer import consume
from app.db import connect, create_tables
from app.events import publish
from app.metrics import record_metrics, start_metrics_server


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    create_tables()  # Before the first request: tables exist before /healthz is OK
    start_metrics_server()
    task = asyncio.create_task(consume())  # Listens to user deletions
    yield
    task.cancel()


class ResourceOut(BaseModel):
    """One resource, as the API sends it."""

    id: int
    name: str
    description: str
    available_from: AwareDatetime
    available_until: AwareDatetime
    owner_id: UUID


class ResourceIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    description: str = ''
    available_from: AwareDatetime
    available_until: AwareDatetime

    @model_validator(mode='after')
    def check_dates(self) -> ResourceIn:
        if self.available_until <= self.available_from:
            raise ValueError('available_until must be after available_from')
        return self


app = FastAPI(
    root_path=os.getenv('ROOT_PATH', ''),
    lifespan=lifespan,
    debug=__debug__,
    redoc_url=None,
)
app.middleware('http')(record_metrics)


def to_resource(row: tuple) -> ResourceOut:
    """Builds a ResourceOut from one row, in the order the SELECTs list the columns."""
    return ResourceOut(
        id=row[0],
        name=row[1],
        description=row[2],
        available_from=row[3],
        available_until=row[4],
        owner_id=row[5],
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
            'SELECT id, name, description, available_from, available_until, owner_id'
            ' FROM resources'
            ' ORDER BY available_from'
        ).fetchall()
    return [to_resource(row) for row in rows]


@app.post('/', status_code=status.HTTP_201_CREATED)
def add_resource(
    resource: ResourceIn,
    user: Annotated[dict, Depends(get_current_user)],
) -> ResourceOut:
    with connect() as conn:
        row = conn.execute(
            'INSERT INTO resources'
            ' (name, description, available_from, available_until, owner_id)'
            ' VALUES (%s, %s, %s, %s, %s)'
            ' RETURNING id, name, description, available_from, available_until, owner_id',
            (
                resource.name,
                resource.description,
                resource.available_from,
                resource.available_until,
                user['sub'],
            ),
        ).fetchone()
    assert row is not None
    return to_resource(row)


@app.get('/{resource_id}')
def get_resource(resource_id: int) -> ResourceOut:
    """One resource, or 404 if there is none with this id."""
    with connect() as conn:
        row = conn.execute(
            'SELECT id, name, description, available_from, available_until, owner_id'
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


@app.delete('/{resource_id}', status_code=status.HTTP_204_NO_CONTENT)
def delete_resource(
    resource_id: int,
    user: Annotated[dict, Depends(get_current_user)],
) -> None:
    """Deletes a resource. Only its owner or an admin may do this."""
    with connect() as conn:
        row = conn.execute(
            'SELECT owner_id FROM resources WHERE id = %s',
            (resource_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail='Resource not found',
            )
        owner_id = row[0]
        if str(owner_id) != user['sub'] and not is_admin(user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail='Only the owner or an admin can delete this resource',
            )
        conn.execute('DELETE FROM resources WHERE id = %s', (resource_id,))
    publish(
        'resource.deleted',
        {'event': 'resource.deleted', 'resource_id': resource_id},
    )
