from __future__ import annotations

from fastapi import FastAPI


app = FastAPI(
    debug=__debug__,
    openapi_url='/openapi.json' if __debug__ else None,
    redoc_url=None,
)


@app.get('/')
def read_root():
    return {'Hello': 'World'}


@app.get('/items/{item_id}')
def read_item(item_id: int, q: str | None = None):
    return {'item_id': item_id, 'q': q}


@app.get('/healthz')
def healthz():
    return {'status': 'ok'}
