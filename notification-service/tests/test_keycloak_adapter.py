from __future__ import annotations

import asyncio

from http import HTTPStatus

import httpx
import pytest

from app.adapters.keycloak_adapter import KeycloakUserDirectory
from app.domain.use_cases.errors import IntegrationFailure, UserNotFound
from tests.fakes import BORROWER_ID


@pytest.fixture(autouse=True)
def _keycloak_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('KEYCLOAK_URL', 'http://keycloak:8080/auth')
    monkeypatch.setenv('KEYCLOAK_REALM', 'shareshelf')
    monkeypatch.setenv('KEYCLOAK_ADMIN_CLIENT_ID', 'notification-service')
    monkeypatch.setenv('KEYCLOAK_ADMIN_CLIENT_SECRET', 'test-secret')


def _directory(user_status: int, user: dict | None = None):
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith('/token'):
            return httpx.Response(HTTPStatus.OK, json={'access_token': 't'})
        assert request.headers['Authorization'] == 'Bearer t'
        return httpx.Response(user_status, json=user or {})

    return KeycloakUserDirectory(transport=httpx.MockTransport(respond))


def test_reads_email_and_first_name() -> None:
    directory = _directory(
        HTTPStatus.OK, {'email': 'alice@example.com', 'firstName': 'Alice'}
    )

    contact = asyncio.run(directory.get_contact(BORROWER_ID))

    assert contact.email == 'alice@example.com'
    assert contact.name == 'Alice'


def test_unknown_user_raises_user_not_found() -> None:
    with pytest.raises(UserNotFound):
        asyncio.run(_directory(HTTPStatus.NOT_FOUND).get_contact(BORROWER_ID))


def test_keycloak_error_raises_integration_failure() -> None:
    with pytest.raises(IntegrationFailure):
        asyncio.run(
            _directory(HTTPStatus.INTERNAL_SERVER_ERROR).get_contact(
                BORROWER_ID
            )
        )
