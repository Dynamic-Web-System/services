from __future__ import annotations

from functools import lru_cache

from app.adapters.keycloak_adapter import KeycloakAdapter
from app.adapters.rabbitmq_adapter import RabbitMQAdapter
from app.domain.use_cases import DeleteUser


@lru_cache
def get_delete_user_use_case() -> DeleteUser:
    return DeleteUser(
        user_port=KeycloakAdapter(),
        publisher=RabbitMQAdapter(),
    )
