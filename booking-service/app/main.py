from __future__ import annotations

import asyncio
import os

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated
from uuid import UUID

import psycopg

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import AwareDatetime, BaseModel, model_validator

from app.auth import get_current_user, is_admin
from app.consumer import consume
from app.db import connect, create_tables
from app.events import publish
from app.metrics import record_metrics, start_metrics_server
from app.resource_client import get_resource


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    create_tables()  # Before the first request: tables exist before /healthz is OK
    start_metrics_server()
    task = asyncio.create_task(consume())
    yield
    task.cancel()


class BookingOut(BaseModel):
    """One booking, as the API sends it."""

    id: int
    resource_id: int
    user_id: UUID
    start: AwareDatetime
    end: AwareDatetime
    status: str


class BookingIn(BaseModel):
    resource_id: int
    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode='after')
    def check_dates(self) -> BookingIn:
        if self.end <= self.start:
            raise ValueError('end must be after start')
        return self


app = FastAPI(
    root_path=os.getenv('ROOT_PATH', ''),
    lifespan=lifespan,
    debug=__debug__,
    redoc_url=None,
)
app.middleware('http')(record_metrics)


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


@app.post('/', status_code=status.HTTP_201_CREATED)
def add_booking(
    booking: BookingIn,
    user: Annotated[dict, Depends(get_current_user)],
) -> BookingOut:
    resource = get_resource(booking.resource_id)
    available_from = datetime.fromisoformat(resource['available_from'])
    available_until = datetime.fromisoformat(resource['available_until'])
    if booking.start < available_from or booking.end > available_until:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail='Booking is outside the time the resource is available',
        )

    try:
        with connect() as conn:
            row = conn.execute(
                'INSERT INTO bookings (resource_id, user_id, period)'
                ' VALUES (%s, %s, tstzrange(%s, %s))'
                ' RETURNING id, resource_id, user_id, lower(period), upper(period), status',
                (booking.resource_id, user['sub'], booking.start, booking.end),
            ).fetchone()
    except psycopg.errors.ExclusionViolation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='That time is already booked',
        ) from None
    assert row is not None
    created = to_booking(row)

    publish(
        'booking.created',
        {
            'event': 'booking.created',
            'booking_id': created.id,
            'resource_id': created.resource_id,
            'resource_name': resource['name'],
            'start': created.start.isoformat(),
            'end': created.end.isoformat(),
            'borrower_id': user['sub'],
            'owner_id': resource['owner_id'],
        },
    )
    return created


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


@app.get('/mine')
def my_bookings(
    user: Annotated[dict, Depends(get_current_user)],
) -> list[BookingOut]:
    """The logged-in user's bookings, earliest first (GET /bookings/mine)."""
    with connect() as conn:
        rows = conn.execute(
            'SELECT id, resource_id, user_id, lower(period), upper(period), status'
            ' FROM bookings'
            ' WHERE user_id = %s'
            ' ORDER BY lower(period)',
            (user['sub'],),
        ).fetchall()
    return [to_booking(row) for row in rows]


@app.get('/all')
def all_bookings(
    user: Annotated[dict, Depends(get_current_user)],
) -> list[BookingOut]:
    if is_admin(user):
        with connect() as conn:
            rows = conn.execute(
                'SELECT id, resource_id, user_id, lower(period), upper(period), status'
                ' FROM bookings'
                ' ORDER BY lower(period) DESC',
            ).fetchall()
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Not Admin',
        )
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


@app.delete('/{booking_id}', status_code=status.HTTP_204_NO_CONTENT)
def cancel_booking(
    booking_id: int,
    user: Annotated[dict, Depends(get_current_user)],
) -> None:
    """Cancels a booking. Only the person who booked it or an admin may do this."""
    with connect() as conn:
        row = conn.execute(
            'SELECT user_id, status FROM bookings WHERE id = %s',
            (booking_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail='Booking not found',
            )
        user_id, booking_status = row
        if str(user_id) != user['sub'] and not is_admin(user):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail='Only the person who booked it or an admin can cancel it',
            )
        if booking_status != 'active':
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail='Booking is already cancelled',
            )
        conn.execute(
            "UPDATE bookings SET status = 'cancelled' WHERE id = %s",
            (booking_id,),
        )
