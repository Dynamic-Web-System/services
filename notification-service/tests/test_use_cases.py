from __future__ import annotations

import asyncio

import pytest

from app.domain import BookingCreatedEvent, UserDeletedEvent
from app.domain.use_cases import ForgetUser, SendBookingNotifications
from app.domain.use_cases.errors import MailDeliveryFailure, UserNotFound
from tests.fakes import (
    BORROWER_ID,
    OWNER_ID,
    FakeMailer,
    FakeRepository,
    FakeUserDirectory,
    booking_created,
    encode,
    user_deleted,
)


MAILS_PER_BOOKING = 2


def _event(**overrides: object) -> BookingCreatedEvent:
    return BookingCreatedEvent.model_validate_json(
        encode(booking_created(**overrides))
    )


def _use_case(
    repository: FakeRepository, mailer: FakeMailer
) -> SendBookingNotifications:
    return SendBookingNotifications(FakeUserDirectory(), repository, mailer)


def test_booking_created_mails_borrower_and_owner() -> None:
    repository, mailer = FakeRepository(), FakeMailer()

    asyncio.run(_use_case(repository, mailer).execute(_event()))

    assert sorted(m.to for m in mailer.sent) == [
        'alice@example.com',
        'bob@example.com',
    ]
    assert {row['status'] for row in repository.rows.values()} == {'sent'}


def test_same_booking_twice_sends_mails_once() -> None:
    repository, mailer = FakeRepository(), FakeMailer()
    use_case = _use_case(repository, mailer)

    asyncio.run(use_case.execute(_event()))
    asyncio.run(use_case.execute(_event()))

    assert len(mailer.sent) == MAILS_PER_BOOKING


def test_failed_mail_is_retried_on_redelivery() -> None:
    repository = FakeRepository()
    asyncio.run(
        _use_case(repository, FakeMailer(MailDeliveryFailure('down'))).execute(
            _event()
        )
    )
    mailer = FakeMailer()

    asyncio.run(_use_case(repository, mailer).execute(_event()))

    assert len(mailer.sent) == MAILS_PER_BOOKING


def test_mail_server_down_marks_failed_without_crashing() -> None:
    repository = FakeRepository()
    mailer = FakeMailer(error=MailDeliveryFailure('connection refused'))

    asyncio.run(_use_case(repository, mailer).execute(_event()))

    assert {row['status'] for row in repository.rows.values()} == {'failed'}


def test_unknown_user_raises_and_sends_nothing() -> None:
    repository, mailer = FakeRepository(), FakeMailer()
    event = _event(owner_id='33333333-3333-3333-3333-333333333333')

    with pytest.raises(UserNotFound):
        asyncio.run(_use_case(repository, mailer).execute(event))
    assert mailer.sent == []


def test_forget_user_removes_only_their_notifications() -> None:
    repository = FakeRepository()
    asyncio.run(_use_case(repository, FakeMailer()).execute(_event()))
    deleted = UserDeletedEvent.model_validate_json(
        encode(user_deleted(BORROWER_ID))
    )

    asyncio.run(ForgetUser(repository).execute(deleted))

    assert [row['recipient_id'] for row in repository.rows.values()] == [
        OWNER_ID
    ]
