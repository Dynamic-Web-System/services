from __future__ import annotations

from http import HTTPStatus

from fastapi.testclient import TestClient
from prometheus_client import generate_latest

from app import main


client = TestClient(main.app)


def test_healthz() -> None:
    response = client.get('/healthz')

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {'status': 'ok'}


def test_metrics_are_registered() -> None:
    text = generate_latest().decode()

    assert 'messages_processed_total' in text
    assert 'mails_sent_total' in text
