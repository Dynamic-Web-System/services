from __future__ import annotations

import asyncio
import os
import smtplib

from email.message import EmailMessage

from app.adapters.metrics import MAILS_SENT
from app.domain import Mail
from app.domain.use_cases.errors import MailDeliveryFailure


class SmtpMailSender:
    def __init__(self) -> None:
        self.host = os.getenv('SMTP_HOST', 'localhost')
        self.port = int(os.getenv('SMTP_PORT', '1025'))
        self.sender = os.getenv(
            'SMTP_FROM', 'ShareShelf <no-reply@shareshelf.local>'
        )

    def _send_blocking(self, mail: Mail) -> None:
        msg = EmailMessage()
        msg['From'] = self.sender
        msg['To'] = mail.to
        msg['Subject'] = mail.subject
        if mail.reply_to:
            msg['Reply-To'] = mail.reply_to
        msg.set_content(mail.body)
        with smtplib.SMTP(self.host, self.port, timeout=10) as smtp:
            smtp.send_message(msg)

    async def send(self, mail: Mail) -> None:
        try:
            # smtplib is blocking
            await asyncio.to_thread(self._send_blocking, mail)
        except (smtplib.SMTPException, OSError, ValueError) as error:
            MAILS_SENT.labels(status='failed').inc()
            raise MailDeliveryFailure(str(error)) from error
        MAILS_SENT.labels(status='sent').inc()
