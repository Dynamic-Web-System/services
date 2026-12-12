from __future__ import annotations

import os

import psycopg


SCHEMA = os.environ.get('DB_SCHEMA', 'resources')

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS resources (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name            text        NOT NULL,
    description     text        NOT NULL DEFAULT '',
    available_from  timestamptz NOT NULL,  -- first moment it can be booked
    available_until timestamptz NOT NULL,  -- last moment it can be booked
    owner_id uuid               NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),

    CHECK (available_until > available_from)  -- until must be after from
);
"""


def connect() -> psycopg.Connection:
    """Opens a connection whose plain table names point at our schema."""
    return psycopg.connect(
        host=os.environ.get('DB_HOST', 'localhost'),
        port=int(os.environ.get('DB_PORT', '5432')),
        dbname=os.environ.get('DB_NAME', 'app'),
        user=os.environ.get('DB_USER', 'app'),
        password=os.environ['DB_PASSWORD'],
        options=f'-c search_path={SCHEMA}',
    )


def create_tables() -> None:
    """Creates the tables if they are missing. Called once at startup."""
    with connect() as conn:
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtext('resource-schema'))"
        )
        conn.execute(SCHEMA_SQL)
