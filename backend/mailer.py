"""Minimal TLS-only SMTP delivery for account verification links."""

from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage


class MailDeliveryError(RuntimeError):
    pass


def send_transactional_email(recipient: str, subject: str, body: str) -> None:
    host = os.environ.get("PONDIQ_SMTP_HOST", "").strip()
    sender = os.environ.get("PONDIQ_SMTP_FROM", "").strip()
    username = os.environ.get("PONDIQ_SMTP_USERNAME", "").strip()
    password = os.environ.get("PONDIQ_SMTP_PASSWORD", "")
    try:
        port = int(os.environ.get("PONDIQ_SMTP_PORT", "587"))
    except ValueError as exc:
        raise MailDeliveryError("PONDIQ_SMTP_PORT must be an integer") from exc
    if not host or not sender or not username or not password or not 1 <= port <= 65535:
        raise MailDeliveryError("Transactional email is not configured; SMTP host, sender, username and password are required")

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
            smtp.login(username, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise MailDeliveryError("Transactional email delivery failed") from exc
