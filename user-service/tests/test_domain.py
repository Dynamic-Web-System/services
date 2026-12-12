from __future__ import annotations

import pytest

from app.domain import UserDeletedEvent


@pytest.mark.parametrize('user_id', ['', '   '])
def test_user_deleted_rejects_empty_user_id(user_id: str) -> None:
    with pytest.raises(ValueError, match='user_id cannot be empty'):
        UserDeletedEvent(user_id=user_id)
