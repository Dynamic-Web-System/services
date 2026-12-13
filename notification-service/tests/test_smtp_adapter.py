from __future__ import annotations

import asyncio

from unittest.mock import MagicMock

import pytest

from app.adapters import smtp_adapter
from app.adapters.smtp_adapter import SmtpMailSender
from app.domain import Mail
from app.domain.use_cases.errors import MailDeliveryFailure


MAIL = Mail(to='alice@example.com', subject='Hi', body='Hello')


def test_sends_over_smtp(monkeypatch: pytest.MonkeyPatch) -> None:
    smtp_class = MagicMock()
    monkeypatch.setattr(smtp_adapter.smtplib, 'SMTP', smtp_class)

    asyncio.run(SmtpMailSender().send(MAIL))

    smtp = smtp_class.return_value.__enter__.return_value
    sent = smtp.send_message.call_args.args[0]
    assert sent['To'] == 'alice@example.com'
    assert sent.get_content() == 'Hello\n'


def test_mail_server_down_raises_delivery_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        smtp_adapter.smtplib,
        'SMTP',
        MagicMock(side_effect=ConnectionRefusedError()),
    )

    with pytest.raises(MailDeliveryFailure):
        asyncio.run(SmtpMailSender().send(MAIL))
