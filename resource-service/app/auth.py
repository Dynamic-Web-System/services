from __future__ import annotations

import os

from typing import Annotated

import jwt

from fastapi import Depends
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

options = {'require': ['exp', 'iss', 'aud', 'sub']}


def verify_token(token: str) -> dict:
    signing_key = jwks_client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=['RS256'],
        audience=KEYCLOAK_AUDIENCE,
        issuer=KEYCLOAK_ISSUER,
    )


bearer = HTTPBearer()


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)],
) -> dict:
    claims = verify_token(credentials.credentials)
    return claims
