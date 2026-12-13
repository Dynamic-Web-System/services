from __future__ import annotations

import logging
import os

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi_keycloak_middleware import (
    ExcludeRule,
    KeycloakConfiguration,
    setup_keycloak_middleware,
)

from app.api.routes import router
from app.metrics import record_metrics, start_metrics_server


logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    start_metrics_server()
    yield


def create_app(*, authenticate_requests: bool = True) -> FastAPI:
    app = FastAPI(
        root_path=os.getenv('ROOT_PATH', ''),
        debug=__debug__,
        redoc_url=None,
        lifespan=lifespan,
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
    # Added last, so it runs first: also counts the 401 of the Keycloak middleware
    app.middleware('http')(record_metrics)
    return app


app = create_app()


@app.get('/healthz')
def healthz():
    return {'status': 'ok'}
