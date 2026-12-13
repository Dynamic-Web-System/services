from __future__ import annotations

from functools import lru_cache

from app.adapters.keycloak_adapter import KeycloakUserDirectory
from app.adapters.postgres_adapter import PostgresNotificationRepository
from app.adapters.rabbitmq_adapter import RabbitMQConsumer
from app.adapters.smtp_adapter import SmtpMailSender
from app.domain.use_cases import ForgetUser, SendBookingNotifications


@lru_cache
def get_repository() -> PostgresNotificationRepository:
    return PostgresNotificationRepository()


@lru_cache
def get_consumer() -> RabbitMQConsumer:
    repository = get_repository()
    return RabbitMQConsumer(
        send_booking_notifications=SendBookingNotifications(
            users=KeycloakUserDirectory(),
            repository=repository,
            mailer=SmtpMailSender(),
        ),
        forget_user=ForgetUser(repository),
    )
