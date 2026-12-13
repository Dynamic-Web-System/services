from __future__ import annotations

from http import HTTPStatus
from urllib.parse import quote
from uuid import UUID

import httpx

from app.adapters.env import required_env
from app.domain import Contact
from app.domain.use_cases.errors import IntegrationFailure, UserNotFound


class KeycloakUserDirectory:
    def __init__(
        self, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.base_url = required_env('KEYCLOAK_URL').rstrip('/')
        self.realm = required_env('KEYCLOAK_REALM')
        self.client_id = required_env('KEYCLOAK_ADMIN_CLIENT_ID')
        self.client_secret = required_env('KEYCLOAK_ADMIN_CLIENT_SECRET')
        self._transport = transport

    async def get_contact(self, user_id: UUID) -> Contact:
        realm_path = quote(self.realm, safe='')
        try:
            async with httpx.AsyncClient(
                transport=self._transport, timeout=10
            ) as client:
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
                response = await client.get(
                    f'{self.base_url}/admin/realms/{realm_path}'
                    f'/users/{user_id}',
                    headers={'Authorization': f'Bearer {admin_token}'},
                )
                if response.status_code == HTTPStatus.NOT_FOUND:
                    raise UserNotFound(f'User {user_id} not found')
                response.raise_for_status()
                user = response.json()
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise IntegrationFailure('Keycloak request failed') from error

        email = user.get('email')
        if not email:
            raise UserNotFound(f'User {user_id} has no e-mail address')
        name = user.get('firstName') or user.get('username') or 'there'
        return Contact(user_id=user_id, email=email, name=name)
