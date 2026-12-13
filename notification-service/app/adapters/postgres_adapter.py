from __future__ import annotations

import os

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import UUID

import psycopg

from app.adapters.env import required_env
from app.domain.use_cases.errors import IntegrationFailure


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS notifications (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    booking_id   bigint      NOT NULL,
    kind         text        NOT NULL
                 CHECK (kind IN ('booking_borrower', 'booking_owner')),
    recipient_id uuid        NOT NULL,
    status       text        NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'sent', 'failed')),
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),

    UNIQUE (booking_id, kind)
);

CREATE INDEX IF NOT EXISTS notifications_recipient_id_idx
    ON notifications (recipient_id);
"""


class _PostgresNotification:
    def __init__(
        self,
        conn: psycopg.AsyncConnection,
        booking_id: int,
        kind: str,
        must_send: bool,
    ) -> None:
        self._conn = conn
        self._booking_id = booking_id
        self._kind = kind
        self.must_send = must_send

    async def set_status(self, status: str) -> None:
        await self._conn.execute(
            """
            UPDATE notifications SET status = %s, updated_at = now()
            WHERE booking_id = %s AND kind = %s
            """,
            (status, self._booking_id, self._kind),
        )


class PostgresNotificationRepository:
    def __init__(self) -> None:
        self.url = required_env('DATABASE_URL')
        self.schema = os.getenv('DB_SCHEMA', 'notifications')

    async def _connect(self) -> psycopg.AsyncConnection:
        return await psycopg.AsyncConnection.connect(
            self.url,
            options=f'-c search_path={self.schema}',
            autocommit=True,
        )

    async def create_tables(self) -> None:
        async with await self._connect() as conn, conn.transaction():
            await conn.execute(
                "SELECT pg_advisory_xact_lock(hashtext('notification-schema'))"
            )
            await conn.execute(SCHEMA_SQL)

    @asynccontextmanager
    async def lock(
        self, booking_id: int, kind: str, recipient_id: UUID
    ) -> AsyncGenerator[_PostgresNotification]:
        try:
            async with await self._connect() as conn, conn.transaction():
                await conn.execute(
                    """
                    INSERT INTO notifications (booking_id, kind, recipient_id)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (booking_id, kind) DO NOTHING
                    """,
                    (booking_id, kind, recipient_id),
                )
                # Locks the row so two replicas never send the same e-mail
                cursor = await conn.execute(
                    """
                    SELECT status FROM notifications
                    WHERE booking_id = %s AND kind = %s
                    FOR UPDATE
                    """,
                    (booking_id, kind),
                )
                row = await cursor.fetchone()
                yield _PostgresNotification(
                    conn,
                    booking_id,
                    kind,
                    must_send=row is not None and row[0] != 'sent',
                )
        except psycopg.Error as error:
            raise IntegrationFailure('Database request failed') from error

    async def delete_for_user(self, user_id: UUID) -> int:
        try:
            async with await self._connect() as conn:
                cursor = await conn.execute(
                    'DELETE FROM notifications WHERE recipient_id = %s',
                    (user_id,),
                )
                return cursor.rowcount
        except psycopg.Error as error:
            raise IntegrationFailure('Database request failed') from error
