from __future__ import annotations

import logging

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi_keycloak_middleware import AuthContext, get_auth_context

from app.domain.use_cases import DeleteUser
from app.domain.use_cases.errors import IntegrationFailure, UserNotFound
from app.wiring import get_delete_user_use_case


logger = logging.getLogger(__name__)
router = APIRouter()


@router.delete('/me', status_code=status.HTTP_204_NO_CONTENT)
async def delete_current_user(
    auth_context: Annotated[AuthContext, Depends(get_auth_context)],
    use_case: Annotated[DeleteUser, Depends(get_delete_user_use_case)],
) -> None:
    user_id = auth_context.claims.get('sub')
    if not isinstance(user_id, str) or not user_id:
        raise HTTPException(
            status_code=401, detail='User ID missing from token'
        )
    try:
        await use_case.execute(user_id)
    except UserNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except IntegrationFailure as error:
        logger.exception(
            'User deletion failed while calling an external service'
        )
        raise HTTPException(
            status_code=502, detail='User deletion failed'
        ) from error
