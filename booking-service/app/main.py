from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import AwareDatetime, BaseModel

from app.auth import get_current_user
from app.db import connect, create_tables


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    create_tables()  # Before the first request: tables exist before /healthz is OK
    yield


class BookingOut(BaseModel):
    """One booking, as the API sends it."""

    id: int
    resource_id: int
    user_id: UUID
    start: AwareDatetime
    end: AwareDatetime
    status: str


app = FastAPI(
    lifespan=lifespan,
    debug=__debug__,
    openapi_url='/openapi.json' if __debug__ else None,
    redoc_url=None,
)


def to_booking(row: tuple) -> BookingOut:
    """Builds a BookingOut from one row, in the order the SELECTs list the columns."""
    return BookingOut(
        id=row[0],
        resource_id=row[1],
        user_id=row[2],
        start=row[3],
        end=row[4],
        status=row[5],
    )


@app.get('/healthz')
def healthz():
    """Used by the Kubernetes probes: keep it above /{booking_id}."""
    return {'status': 'ok'}


@app.get('/me')
def test_user(claims: Annotated[dict, Depends(get_current_user)]):
    return claims


@app.get('/')
def list_bookings(resource_id: int) -> list[BookingOut]:
    """Active bookings of one resource, earliest first (GET /bookings?resource_id=1)."""
    with connect() as conn:
        rows = conn.execute(
            'SELECT id, resource_id, user_id, lower(period), upper(period), status'
            ' FROM bookings'
            " WHERE resource_id = %s AND status = 'active'"
            ' ORDER BY lower(period)',
            (resource_id,),
        ).fetchall()
    return [to_booking(row) for row in rows]


@app.get('/{booking_id}')
def get_booking(booking_id: int) -> BookingOut:
    """One booking, or 404 if there is none with this id."""
    with connect() as conn:
        row = conn.execute(
            'SELECT id, resource_id, user_id, lower(period), upper(period), status'
            ' FROM bookings'
            ' WHERE id = %s',
            (booking_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail='Booking not found',
        )
    return to_booking(row)
