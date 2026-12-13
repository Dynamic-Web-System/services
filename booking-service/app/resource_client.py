from __future__ import annotations

import os

import httpx

from fastapi import HTTPException, status


def get_resource(resource_id: int) -> dict:
    url = os.environ['RESOURCE_SERVICE_URL']
    try:
        response = httpx.get(f'{url}/{resource_id}', timeout=5)
        if response.status_code == status.HTTP_404_NOT_FOUND:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail='Resource not found',
            )
        response.raise_for_status()
    except httpx.HTTPError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail='Resource service unavailable',
        ) from None
    return response.json()
