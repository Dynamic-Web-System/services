from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from http import HTTPStatus
from unittest.mock import MagicMock

import pytest

from fastapi.testclient import TestClient

from app import main
from app.auth import get_current_user


OWNER = {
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

FROM = datetime(2026, 12, 20, 8, tzinfo=UTC)
UNTIL = datetime(2026, 12, 27, 18, tzinfo=UTC)
ROW = (1, 'Drill', 'Bosch, with bits', FROM, UNTIL, OWNER['sub'])

NEW_RESOURCE = {
    'name': 'Drill',
    'description': 'Bosch, with bits',
    'available_from': FROM.isoformat(),
    'available_until': UNTIL.isoformat(),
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
def client() -> Iterator[TestClient]:
    # Without "with", TestClient skips the lifespan: no tables, no consumer
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def login(user: dict) -> None:
    """Every request now counts as this user, without Keycloak."""
    main.app.dependency_overrides[get_current_user] = lambda: user


def test_healthz(client: TestClient) -> None:
    response = client.get('/healthz')

    assert response.status_code == HTTPStatus.OK


def test_list_resources(client: TestClient, db: MagicMock) -> None:
    db.execute.return_value.fetchall.return_value = [ROW]

    response = client.get('/')

    assert response.status_code == HTTPStatus.OK
    assert response.json()[0]['name'] == 'Drill'


def test_get_resource(client: TestClient, db: MagicMock) -> None:
    db.execute.return_value.fetchone.return_value = ROW

    response = client.get('/1')

    assert response.status_code == HTTPStatus.OK
    assert response.json()['owner_id'] == OWNER['sub']


def test_get_unknown_resource_returns_404(
    client: TestClient, db: MagicMock
) -> None:
    db.execute.return_value.fetchone.return_value = None

    response = client.get('/9999')

    assert response.status_code == HTTPStatus.NOT_FOUND


def test_create_requires_login(client: TestClient, db: MagicMock) -> None:
    response = client.post('/', json=NEW_RESOURCE)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    db.execute.assert_not_called()


def test_create_rejects_end_before_start(
    client: TestClient, db: MagicMock
) -> None:
    login(OWNER)
    body = {**NEW_RESOURCE, 'available_until': FROM.isoformat()}

    response = client.post('/', json=body)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    db.execute.assert_not_called()


def test_create_rejects_empty_name(client: TestClient, db: MagicMock) -> None:
    login(OWNER)

    response = client.post('/', json={**NEW_RESOURCE, 'name': ''})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT


def test_create_saves_the_logged_in_user_as_owner(
    client: TestClient, db: MagicMock
) -> None:
    login(OWNER)
    db.execute.return_value.fetchone.return_value = ROW

    response = client.post('/', json=NEW_RESOURCE)

    assert response.status_code == HTTPStatus.CREATED
    params = db.execute.call_args.args[1]
    assert params[-1] == OWNER['sub']  # owner_id comes from the token


def test_delete_requires_login(client: TestClient, db: MagicMock) -> None:
    response = client.delete('/1')

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_delete_unknown_resource_returns_404(
    client: TestClient, db: MagicMock, publish: MagicMock
) -> None:
    login(OWNER)
    db.execute.return_value.fetchone.return_value = None

    response = client.delete('/9999')

    assert response.status_code == HTTPStatus.NOT_FOUND
    publish.assert_not_called()


def test_delete_by_other_user_is_forbidden(
    client: TestClient, db: MagicMock, publish: MagicMock
) -> None:
    login(OTHER)
    db.execute.return_value.fetchone.return_value = (OWNER['sub'],)

    response = client.delete('/1')

    assert response.status_code == HTTPStatus.FORBIDDEN
    publish.assert_not_called()  # No event: nothing was deleted


def test_delete_by_owner_publishes_event(
    client: TestClient, db: MagicMock, publish: MagicMock
) -> None:
    login(OWNER)
    db.execute.return_value.fetchone.return_value = (OWNER['sub'],)

    response = client.delete('/1')

    assert response.status_code == HTTPStatus.NO_CONTENT
    publish.assert_called_once_with(
        'resource.deleted', {'event': 'resource.deleted', 'resource_id': 1}
    )


def test_admin_can_delete_any_resource(
    client: TestClient, db: MagicMock, publish: MagicMock
) -> None:
    login(ADMIN)
    db.execute.return_value.fetchone.return_value = (OWNER['sub'],)

    response = client.delete('/1')

    assert response.status_code == HTTPStatus.NO_CONTENT
    publish.assert_called_once()
