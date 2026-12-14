from __future__ import annotations

import time

from http import HTTPStatus
from types import SimpleNamespace

import jwt
import pytest

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import auth


ISSUER = 'https://keycloak.test/realms/shareshelf'
AUDIENCE = 'shareshelf-api'
PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def fake_keycloak(monkeypatch: pytest.MonkeyPatch) -> None:
    """Our own key pair stands in for Keycloak's signing key."""
    monkeypatch.setattr(auth, 'KEYCLOAK_ISSUER', ISSUER)
    monkeypatch.setattr(auth, 'KEYCLOAK_AUDIENCE', AUDIENCE)
    monkeypatch.setattr(
        auth.jwks_client,
        'get_signing_key_from_jwt',
        lambda token: SimpleNamespace(key=PRIVATE_KEY.public_key()),
    )


def make_token(**changes: object) -> str:
    claims = {
        'sub': 'user-1',
        'iss': ISSUER,
        'aud': AUDIENCE,
        'exp': int(time.time()) + 300,
        **changes,
    }
    return jwt.encode(claims, PRIVATE_KEY, algorithm='RS256')


def current_user(token: str) -> dict:
    credentials = HTTPAuthorizationCredentials(
        scheme='Bearer', credentials=token
    )
    return auth.get_current_user(credentials)


def test_valid_token_returns_its_claims() -> None:
    assert current_user(make_token())['sub'] == 'user-1'


@pytest.mark.parametrize(
    'changes',
    [
        {'exp': int(time.time()) - 10},  # Expired
        {'aud': 'another-api'},  # Token meant for another API
        {'iss': 'https://evil.test/realms/shareshelf'},  # Another issuer
    ],
)
def test_bad_token_returns_401(changes: dict) -> None:
    with pytest.raises(HTTPException) as error:
        current_user(make_token(**changes))

    assert error.value.status_code == HTTPStatus.UNAUTHORIZED


def test_token_signed_with_another_key_returns_401() -> None:
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    token = jwt.encode(
        {
            'sub': 'x',
            'iss': ISSUER,
            'aud': AUDIENCE,
            'exp': int(time.time()) + 300,
        },
        other_key,
        algorithm='RS256',
    )

    with pytest.raises(HTTPException) as error:
        current_user(token)

    assert error.value.status_code == HTTPStatus.UNAUTHORIZED


def test_unreachable_keycloak_returns_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unreachable(token: str) -> None:
        raise jwt.PyJWKClientConnectionError('down')

    monkeypatch.setattr(
        auth.jwks_client, 'get_signing_key_from_jwt', unreachable
    )

    with pytest.raises(HTTPException) as error:
        current_user(make_token())

    assert error.value.status_code == HTTPStatus.SERVICE_UNAVAILABLE


def test_is_admin() -> None:
    assert auth.is_admin({'realm_access': {'roles': ['admin']}})
    assert not auth.is_admin({'realm_access': {'roles': ['user']}})
    assert not auth.is_admin({})
