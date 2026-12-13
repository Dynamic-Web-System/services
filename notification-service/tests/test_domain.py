from __future__ import annotations

import pytest

from pydantic import ValidationError

from app.domain import BookingCreatedEvent, Contact, UserDeletedEvent
from app.domain.mails import borrower_mail, owner_mail
from tests.fakes import (
    BORROWER_ID,
    OWNER_ID,
    booking_created,
    encode,
)


def test_parses_user_service_format() -> None:
    body = (
        b'{"event": "user.deleted", "user_id": "%s"}'
        % str(BORROWER_ID).encode()
    )

    assert UserDeletedEvent.model_validate_json(body).user_id == BORROWER_ID


def test_rejects_invalid_json() -> None:
    with pytest.raises(ValidationError):
        BookingCreatedEvent.model_validate_json(b'not json')


def test_rejects_missing_field() -> None:
    event = booking_created()
    del event['owner_id']

    with pytest.raises(ValidationError):
        BookingCreatedEvent.model_validate_json(encode(event))


def test_rejects_wrong_event_name() -> None:
    with pytest.raises(ValidationError):
        UserDeletedEvent.model_validate_json(encode(booking_created()))


def test_mail_contents() -> None:
    event = BookingCreatedEvent.model_validate_json(encode(booking_created()))
    alice = Contact(BORROWER_ID, 'alice@example.com', 'Alice')
    bob = Contact(OWNER_ID, 'bob@example.com', 'Bob')

    to_borrower = borrower_mail(event, alice, bob)
    to_owner = owner_mail(event, alice, bob)

    assert to_borrower.to == 'alice@example.com'
    assert 'TI-83 calculator' in to_borrower.body
    assert '2026-12-15 09:00 to 2026-12-20 18:00' in to_borrower.body
    assert to_owner.to == 'bob@example.com'
    assert 'Alice booked your item' in to_owner.body


def test_mails_give_the_other_person_contact() -> None:
    event = BookingCreatedEvent.model_validate_json(encode(booking_created()))
    alice = Contact(BORROWER_ID, 'alice@example.com', 'Alice')
    bob = Contact(OWNER_ID, 'bob@example.com', 'Bob')

    to_borrower = borrower_mail(event, alice, bob)
    to_owner = owner_mail(event, alice, bob)

    assert to_borrower.reply_to == 'bob@example.com'
    assert 'write to Bob at bob@example.com' in to_borrower.body
    assert to_owner.reply_to == 'alice@example.com'
    assert 'write to Alice at alice@example.com' in to_owner.body
