from __future__ import annotations

import asyncio

from unittest.mock import MagicMock

import pytest

from prometheus_client import REGISTRY

from app.adapters import smtp_adapter
from app.adapters.smtp_adapter import SmtpMailSender
from app.domain import Mail
from app.domain.use_cases.errors import MailDeliveryFailure


MAIL = Mail(to='alice@example.com', subject='Hi', body='Hello')


def _mails(status: str) -> float:
    return (
        REGISTRY.get_sample_value('mails_sent_total', {'status': status}) or 0
    )


def test_sends_over_smtp(monkeypatch: pytest.MonkeyPatch) -> None:
    smtp_class = MagicMock()
    monkeypatch.setattr(smtp_adapter.smtplib, 'SMTP', smtp_class)
    before = _mails('sent')

    asyncio.run(SmtpMailSender().send(MAIL))

    assert _mails('sent') == before + 1

    smtp = smtp_class.return_value.__enter__.return_value
    sent = smtp.send_message.call_args.args[0]
    assert sent['To'] == 'alice@example.com'
    assert sent['Reply-To'] is None
    assert sent.get_content() == 'Hello\n'


def test_mail_server_down_raises_delivery_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        smtp_adapter.smtplib,
        'SMTP',
        MagicMock(side_effect=ConnectionRefusedError()),
    )

    before = _mails('failed')

    with pytest.raises(MailDeliveryFailure):
        asyncio.run(SmtpMailSender().send(MAIL))

    assert _mails('failed') == before + 1


def test_sets_reply_to(monkeypatch: pytest.MonkeyPatch) -> None:
    smtp_class = MagicMock()
    monkeypatch.setattr(smtp_adapter.smtplib, 'SMTP', smtp_class)
    mail = Mail(
        to='alice@example.com',
        subject='Hi',
        body='Hello',
        reply_to='bob@example.com',
    )

    asyncio.run(SmtpMailSender().send(mail))

    smtp = smtp_class.return_value.__enter__.return_value
    assert smtp.send_message.call_args.args[0]['Reply-To'] == 'bob@example.com'
