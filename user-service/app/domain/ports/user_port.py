from __future__ import annotations

from typing import Protocol


class UserPort(Protocol):
    async def delete_user(self, user_id: str) -> None: ...
