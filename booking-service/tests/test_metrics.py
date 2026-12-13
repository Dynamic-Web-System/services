from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app.metrics import record_metrics


app = FastAPI()
app.middleware('http')(record_metrics)


@app.get('/healthz')
def healthz() -> dict[str, str]:
    return {'status': 'ok'}


@app.get('/things/{thing_id}')
def get_thing(thing_id: int) -> dict[str, int]:
    return {'id': thing_id}


@app.get('/broken')
def broken() -> None:
    raise RuntimeError('boom')


client = TestClient(app, raise_server_exceptions=False)


def _requests(handler: str, status: str) -> float:
    labels = {'method': 'GET', 'handler': handler, 'status': status}
    return REGISTRY.get_sample_value('http_requests_total', labels) or 0


def test_counts_requests_by_route_template() -> None:
    before = _requests('/things/{thing_id}', '200')

    client.get('/things/42')

    assert _requests('/things/{thing_id}', '200') == before + 1
    assert _requests('/things/42', '200') == 0


def test_counts_server_errors() -> None:
    before = _requests('/broken', '500')

    client.get('/broken')

    assert _requests('/broken', '500') == before + 1


def test_unknown_route_is_grouped() -> None:
    before = _requests('unmatched', '404')

    client.get('/no/such/page')

    assert _requests('unmatched', '404') == before + 1


def test_probes_are_not_counted() -> None:
    client.get('/healthz')

    assert _requests('/healthz', '200') == 0
