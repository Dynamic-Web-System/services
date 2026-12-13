from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _Event(BaseModel):
    model_config = ConfigDict(extra='ignore', frozen=True)


class BookingCreatedEvent(_Event):
    event: Literal['booking.created']
    booking_id: int
    resource_id: int
    resource_name: str = Field(min_length=1, max_length=200)
    start: datetime
    end: datetime
    borrower_id: UUID
    owner_id: UUID


class UserDeletedEvent(_Event):
    event: Literal['user.deleted']
    user_id: UUID
