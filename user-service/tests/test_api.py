from __future__ import annotations

from collections.abc import Iterator
from http import HTTPStatus

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi_keycloak_middleware import (
    AuthContext,
    PrincipalType,
    get_auth_context,
)

from app.domain.use_cases.errors import UserNotFound
from app.main import create_app
from app.wiring import get_delete_user_use_case


class FakeDeleteUser:
    async def execute(self, user_id: str) -> None:
        raise UserNotFound('User not found')


def authenticated_user() -> AuthContext:
    return AuthContext(
        principal_type=PrincipalType.USER,
        claims={'sub': 'user-123'},
    )


@pytest.fixture
def test_app() -> Iterator[FastAPI]:
    app = create_app(authenticate_requests=False)
    app.dependency_overrides[get_delete_user_use_case] = FakeDeleteUser
    yield app
    app.dependency_overrides.clear()


@pytest.fixture
def client(test_app: FastAPI) -> Iterator[TestClient]:
    with TestClient(test_app) as test_client:
        yield test_client


def test_delete_current_user_requires_authenticated_request(
    client: TestClient,
) -> None:
    response = client.delete('/me')

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_delete_current_user_returns_404_for_missing_user(
    client: TestClient, test_app: FastAPI
) -> None:
    test_app.dependency_overrides[get_auth_context] = authenticated_user

    response = client.delete('/me')

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json() == {'detail': 'User not found'}
