from __future__ import annotations

import os

from http import HTTPStatus
from urllib.parse import quote

import httpx

from app.domain.use_cases.errors import IntegrationFailure, UserNotFound


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f'{name} must be configured')
    return value


class KeycloakAdapter:
    def __init__(self) -> None:
        self.base_url = _required_env('KEYCLOAK_URL').rstrip('/')
        self.realm = _required_env('KEYCLOAK_REALM')
        self.client_id = _required_env('KEYCLOAK_ADMIN_CLIENT_ID')
        self.client_secret = _required_env('KEYCLOAK_ADMIN_CLIENT_SECRET')

    async def delete_user(self, user_id: str) -> None:
        realm_path = quote(self.realm, safe='')
        try:
            async with httpx.AsyncClient() as client:
                token_response = await client.post(
                    f'{self.base_url}/realms/{realm_path}'
                    '/protocol/openid-connect/token',
                    data={
                        'grant_type': 'client_credentials',
                        'client_id': self.client_id,
                        'client_secret': self.client_secret,
                    },
                )
                token_response.raise_for_status()
                admin_token = token_response.json()['access_token']
                response = await client.delete(
                    f'{self.base_url}/admin/realms/{realm_path}'
                    f'/users/{quote(user_id, safe="")}',
                    headers={'Authorization': f'Bearer {admin_token}'},
                )
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise IntegrationFailure('Keycloak request failed') from error

        if response.status_code == HTTPStatus.NOT_FOUND:
            raise UserNotFound('User not found')
        try:
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise IntegrationFailure('Keycloak request failed') from error
