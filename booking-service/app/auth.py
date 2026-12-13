from __future__ import annotations

import os

from typing import Annotated

import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient


KEYCLOAK_AUDIENCE = os.environ.get('KEYCLOAK_AUDIENCE')
KEYCLOAK_ISSUER = os.environ.get('KEYCLOAK_ISSUER')
KEYCLOAK_URL = os.environ.get(
    'KEYCLOAK_URL', 'https://app.group-17-m7011e-ltu.se/auth'
)
KEYCLOAK_REALM = os.environ.get('KEYCLOAK_REALM', 'shareshelf')

JWKS_URL = (
    f'{KEYCLOAK_URL}/realms/{KEYCLOAK_REALM}/protocol/openid-connect/certs'
)
jwks_client = PyJWKClient(JWKS_URL)

bearer = HTTPBearer()


def verify_token(token: str) -> dict:
    signing_key = jwks_client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=['RS256'],
        audience=KEYCLOAK_AUDIENCE,
        issuer=KEYCLOAK_ISSUER,
        options={'require': ['exp', 'iss', 'aud', 'sub']},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)],
) -> dict:
    """FastAPI dependency: 401 unless the request has a valid Keycloak token."""
    try:
        return verify_token(credentials.credentials)
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Cannot reach Keycloak',
        ) from None
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid token',
            headers={'WWW-Authenticate': 'Bearer'},
        ) from None


def is_admin(claims: dict) -> bool:
    """True if the user has the realm role 'admin' in Keycloak."""
    return 'admin' in claims.get('realm_access', {}).get('roles', [])
