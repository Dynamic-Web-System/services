from __future__ import annotations

from http import HTTPStatus

from fastapi.testclient import TestClient

from app import main


client = TestClient(main.app)


def test_healthz() -> None:
    response = client.get('/healthz')

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'status': 'ok'}
