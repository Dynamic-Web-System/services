from __future__ import annotations

import os

import psycopg


SCHEMA = os.environ.get('DB_SCHEMA', 'bookings')

# Runs on every start. "IF NOT EXISTS" makes it safe to repeat: existing
# tables are left alone. To CHANGE a table later, add a new statement below
# (or move to a migration tool such as Alembic).
SCHEMA_SQL = """
-- Lets the exclusion constraint below compare resource_id with "=".
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE IF NOT EXISTS bookings (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    resource_id bigint      NOT NULL,  -- id from resource-service (no foreign
                                       -- key: that table is in another schema)
    user_id     uuid        NOT NULL,  -- Keycloak's user id (token "sub")
    period      tstzrange   NOT NULL,  -- start and end time, as one range
    status      text        NOT NULL DEFAULT 'active'
                            CHECK (status IN ('active', 'cancelled')),
    created_at  timestamptz NOT NULL DEFAULT now(),

    CHECK (NOT isempty(period)),       -- end must be after start

    -- No two ACTIVE bookings of the same resource may overlap in time.
    -- PostgreSQL enforces this itself, even for two requests at once.
    CONSTRAINT no_double_booking EXCLUDE USING gist (
        resource_id WITH =,
        period WITH &&
    ) WHERE (status = 'active')
);

CREATE INDEX IF NOT EXISTS bookings_user_id_idx ON bookings (user_id);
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
    with connect() as conn:  # Commits at the end, or rolls back on error
        # Two replicas start at the same time: this lock makes the second
        # one wait until the first has finished, instead of both racing.
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('booking-schema'))")
        conn.execute(SCHEMA_SQL)
