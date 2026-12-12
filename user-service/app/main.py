from __future__ import annotations

import logging
import os

from fastapi import FastAPI
from fastapi_keycloak_middleware import (
    ExcludeRule,
    KeycloakConfiguration,
    setup_keycloak_middleware,
)

from app.api.routes import router


logging.basicConfig(level=logging.INFO)


def create_app(*, authenticate_requests: bool = True) -> FastAPI:
    app = FastAPI(
        debug=__debug__,
        openapi_url='/openapi.json' if __debug__ else None,
        redoc_url=None,
    )
    app.include_router(router)

    if authenticate_requests:
        keycloak_base_url = os.environ['KEYCLOAK_URL'].rstrip('/')
        realm = os.environ['KEYCLOAK_REALM']
        issuer = os.getenv(
            'KEYCLOAK_ISSUER',
            f'{keycloak_base_url}/realms/{realm}',
        ).rstrip('/')
        audience = os.getenv('KEYCLOAK_API_AUDIENCE', 'shareshelf-api')
        setup_keycloak_middleware(
            app,
            keycloak_configuration=KeycloakConfiguration(
                # The Keycloak client joins endpoint paths against this URL;
                # keep the trailing slash so a legacy /auth prefix is retained.
                url=f'{keycloak_base_url}/',
                realm=realm,
                client_id=os.environ['KEYCLOAK_ADMIN_CLIENT_ID'],
                required_claims=['sub'],
                validation_options={
                    'check_claims': {
                        'iss': issuer,
                        'aud': audience,
                        'exp': None,
                    }
                },
            ),
            exclude_patterns=[
                '/healthz',
                '/openapi.json',
                ExcludeRule(prefix='/docs'),
            ],
        )
    return app


app = create_app()


@app.get('/healthz')
def healthz():
    return {'status': 'ok'}
