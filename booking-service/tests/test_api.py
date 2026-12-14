from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from http import HTTPStatus
from unittest.mock import MagicMock

import psycopg
import pytest

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main
from app.auth import get_current_user


BORROWER = {
    'sub': '0b0b0b0b-0000-4000-8000-000000000001',
    'realm_access': {'roles': ['user']},
}
OTHER = {
    'sub': '0b0b0b0b-0000-4000-8000-000000000002',
    'realm_access': {'roles': ['user']},
}
ADMIN = {
    'sub': '0b0b0b0b-0000-4000-8000-000000000003',
    'realm_access': {'roles': ['admin']},
}
OWNER_ID = '0b0b0b0b-0000-4000-8000-000000000004'

START = datetime(2026, 12, 21, 10, tzinfo=UTC)
END = datetime(2026, 12, 21, 12, tzinfo=UTC)
ROW = (7, 1, BORROWER['sub'], START, END, 'active')

RESOURCE = {
    'id': 1,
    'name': 'Drill',
    'owner_id': OWNER_ID,
    'available_from': '2026-12-20T08:00:00Z',
    'available_until': '2026-12-27T18:00:00Z',
}
NEW_BOOKING = {
    'resource_id': 1,
    'start': START.isoformat(),
    'end': END.isoformat(),
}


@pytest.fixture
def db(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """A fake database connection: each test decides what the queries return."""
    conn = MagicMock()
    connect = MagicMock()
    connect.return_value.__enter__.return_value = (
        conn  # "with connect() as conn"
    )
    monkeypatch.setattr(main, 'connect', connect)
    return conn


@pytest.fixture
def publish(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Records the RabbitMQ events instead of sending them."""
    fake = MagicMock()
    monkeypatch.setattr(main, 'publish', fake)
    return fake


@pytest.fixture
def resource(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Stands in for the HTTP call to resource-service."""
    fake = MagicMock(return_value=RESOURCE)
    monkeypatch.setattr(main, 'get_resource', fake)
    return fake


@pytest.fixture
def client() -> Iterator[TestClient]:
    # Without "with", TestClient skips the lifespan: no tables, no consumer
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def login(user: dict) -> None:
    """Every request now counts as this user, without Keycloak."""
    main.app.dependency_overrides[get_current_user] = lambda: user


# ---------- Creating a booking ----------


def test_create_requires_login(client: TestClient, db: MagicMock) -> None:
    response = client.post('/', json=NEW_BOOKING)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    db.execute.assert_not_called()


def test_create_rejects_end_before_start(
    client: TestClient, db: MagicMock
) -> None:
    login(BORROWER)
    body = {**NEW_BOOKING, 'end': START.isoformat()}

    response = client.post('/', json=body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_create_for_unknown_resource_returns_404(
    client: TestClient, db: MagicMock, resource: MagicMock
) -> None:
    login(BORROWER)
    resource.side_effect = HTTPException(
        HTTPStatus.NOT_FOUND, 'Resource not found'
    )

    response = client.post('/', json=NEW_BOOKING)

    assert response.status_code == HTTPStatus.NOT_FOUND
    db.execute.assert_not_called()


def test_create_outside_availability_returns_422(
    client: TestClient, db: MagicMock, resource: MagicMock
) -> None:
    login(BORROWER)
    body = {
        **NEW_BOOKING,
        'start': '2026-12-01T10:00:00Z',  # Before available_from
        'end': '2026-12-01T12:00:00Z',
    }

    response = client.post('/', json=body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    db.execute.assert_not_called()


def test_create_overlapping_booking_returns_409(
    client: TestClient, db: MagicMock, resource: MagicMock, publish: MagicMock
) -> None:
    login(BORROWER)
    db.execute.side_effect = (
        psycopg.errors.ExclusionViolation()
    )  # no_double_booking

    response = client.post('/', json=NEW_BOOKING)

    assert response.status_code == HTTPStatus.CONFLICT
    publish.assert_not_called()


def test_create_publishes_booking_created(
    client: TestClient, db: MagicMock, resource: MagicMock, publish: MagicMock
) -> None:
    login(BORROWER)
    db.execute.return_value.fetchone.return_value = ROW

    response = client.post('/', json=NEW_BOOKING)

    assert response.status_code == HTTPStatus.CREATED
    queue, event = publish.call_args.args
    assert queue == 'booking.created'
    assert event['borrower_id'] == BORROWER['sub']  # From the token
    assert event['owner_id'] == OWNER_ID  # From resource-service
    assert event['resource_name'] == 'Drill'


# ---------- Reading bookings ----------


def test_healthz(client: TestClient) -> None:
    assert client.get('/healthz').status_code == HTTPStatus.OK


def test_list_bookings_of_a_resource(client: TestClient, db: MagicMock) -> None:
    db.execute.return_value.fetchall.return_value = [ROW]

    response = client.get('/', params={'resource_id': 1})

    assert response.status_code == HTTPStatus.OK
    assert len(response.json()) == 1


def test_list_bookings_needs_resource_id(client: TestClient) -> None:
    response = client.get('/')

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_my_bookings_uses_the_token_user(
    client: TestClient, db: MagicMock
) -> None:
    login(BORROWER)
    db.execute.return_value.fetchall.return_value = [ROW]

    response = client.get('/mine')

    assert response.status_code == HTTPStatus.OK
    assert db.execute.call_args.args[1] == (BORROWER['sub'],)


def test_my_bookings_requires_login(client: TestClient) -> None:
    assert client.get('/mine').status_code == HTTPStatus.UNAUTHORIZED


def test_all_bookings_is_admin_only(client: TestClient, db: MagicMock) -> None:
    login(BORROWER)

    response = client.get('/all')

    assert response.status_code == HTTPStatus.FORBIDDEN
    db.execute.assert_not_called()


def test_admin_sees_all_bookings(client: TestClient, db: MagicMock) -> None:
    login(ADMIN)
    db.execute.return_value.fetchall.return_value = [ROW, ROW]

    response = client.get('/all')

    assert response.status_code == HTTPStatus.OK
    assert len(response.json()) == 2  # noqa: PLR2004


def test_get_booking(client: TestClient, db: MagicMock) -> None:
    db.execute.return_value.fetchone.return_value = ROW

    response = client.get('/7')

    assert response.status_code == HTTPStatus.OK
    assert response.json()['id'] == 7  # noqa: PLR2004


def test_get_unknown_booking_returns_404(
    client: TestClient, db: MagicMock
) -> None:
    db.execute.return_value.fetchone.return_value = None

    assert client.get('/9999').status_code == HTTPStatus.NOT_FOUND


# ---------- Cancelling ----------


def test_cancel_unknown_booking_returns_404(
    client: TestClient, db: MagicMock
) -> None:
    login(BORROWER)
    db.execute.return_value.fetchone.return_value = None

    assert client.delete('/9999').status_code == HTTPStatus.NOT_FOUND


def test_cancel_by_other_user_is_forbidden(
    client: TestClient, db: MagicMock
) -> None:
    login(OTHER)
    db.execute.return_value.fetchone.return_value = (BORROWER['sub'], 'active')

    response = client.delete('/7')

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_cancel_twice_returns_409(client: TestClient, db: MagicMock) -> None:
    login(BORROWER)
    db.execute.return_value.fetchone.return_value = (
        BORROWER['sub'],
        'cancelled',
    )

    response = client.delete('/7')

    assert response.status_code == HTTPStatus.CONFLICT


def test_borrower_can_cancel(client: TestClient, db: MagicMock) -> None:
    login(BORROWER)
    db.execute.return_value.fetchone.return_value = (BORROWER['sub'], 'active')

    response = client.delete('/7')

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert "SET status = 'cancelled'" in db.execute.call_args.args[0]


def test_admin_can_cancel_any_booking(
    client: TestClient, db: MagicMock
) -> None:
    login(ADMIN)
    db.execute.return_value.fetchone.return_value = (BORROWER['sub'], 'active')

    assert client.delete('/7').status_code == HTTPStatus.NO_CONTENT
