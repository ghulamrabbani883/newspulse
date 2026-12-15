import smtplib
from email.message import EmailMessage
from email.utils import parseaddr
from ssl import create_default_context

from app.core.config import settings


def send_email_message(
    *,
    to_email: str,
    subject: str,
    body: str,
) -> None:
    """Send a plain-text email through the configured SMTP server."""

    if not settings.smtp_host or not settings.smtp_sender:
        raise ValueError("SMTP host and sender must be configured.")

    if not to_email or parseaddr(to_email)[1] != to_email:
        raise ValueError("A valid recipient email address is required.")

    if not subject.strip() or not body.strip():
        raise ValueError("Email subject and body cannot be empty.")

    message = EmailMessage()
    message["From"] = settings.smtp_sender
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    context = create_default_context()

    if settings.smtp_use_ssl:
        with smtplib.SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            timeout=settings.smtp_timeout_seconds,
            context=context,
        ) as server:
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)

            server.send_message(message)

        return

    with smtplib.SMTP(
        settings.smtp_host,
        settings.smtp_port,
        timeout=settings.smtp_timeout_seconds,
    ) as server:
        server.ehlo()

        if settings.smtp_use_tls:
            server.starttls(context=context)
            server.ehlo()

        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)

        server.send_message(message)
