"""Интерфейс отправки почты и реализация через SMTP."""

import asyncio
import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from aiohttp import web

import config

log = logging.getLogger(__name__)
Attachment = tuple[bytes, str]


class MailDeliveryError(Exception):
    pass


class Mailer(Protocol):
    async def send(
        self, recipient: str, subject: str, text: str, attachment: Attachment | None = None,
    ) -> None: ...


@dataclass(frozen=True)
class SMTPMailer:
    host: str
    port: int
    security: str
    sender: str
    username: str
    password: str

    async def send(
        self, recipient: str, subject: str, text: str, attachment: Attachment | None = None,
    ) -> None:
        try:
            await asyncio.to_thread(self._send, recipient, subject, text, attachment)
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            log.warning("Не удалось отправить письмо (%s)", type(exc).__name__)
            raise MailDeliveryError from exc

    def _send(self, recipient: str, subject: str, text: str, attachment: Attachment | None) -> None:
        message = EmailMessage()
        message["From"] = self.sender
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(text)
        if attachment:
            data, filename = attachment
            subtype = "png" if filename.endswith(".png") else "jpeg"
            message.add_attachment(data, maintype="image", subtype=subtype, filename=filename)

        context = ssl.create_default_context()
        if self.security == "ssl":
            client = smtplib.SMTP_SSL(self.host, self.port, timeout=10, context=context)
        else:
            client = smtplib.SMTP(self.host, self.port, timeout=10)
        with client:
            if self.security == "starttls":
                client.starttls(context=context)
            if self.username:
                client.login(self.username, self.password)
            client.send_message(message)


def configured_mailer() -> Mailer | None:
    if not config.SMTP_HOST:
        return None
    try:
        port = int(config.SMTP_PORT)
    except ValueError:
        port = 0
    if not 1 <= port <= 65535 or config.SMTP_SECURITY not in {"ssl", "starttls"} or not config.SMTP_FROM:
        log.error("Проверьте SMTP_PORT, SMTP_SECURITY и SMTP_FROM.")
        return None
    return SMTPMailer(
        config.SMTP_HOST, port, config.SMTP_SECURITY, config.SMTP_FROM, config.SMTP_USER, config.SMTP_PASSWORD,
    )


MAILER = web.AppKey[Mailer | None]("mailer")
