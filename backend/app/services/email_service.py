import logging
from email.utils import parseaddr

import httpx

from app.core.config import settings

log = logging.getLogger("paysplit.email")

BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"


def send_email(to: str, subject: str, html: str) -> None:
    """Send an HTML email through the Brevo transactional email API."""

    required_settings = {
        "BREVO_API_KEY": settings.brevo_api_key,
        "EMAIL_FROM": settings.email_from,
    }

    missing = [
        name for name, value in required_settings.items()
        if not value or not value.strip()
    ]

    if missing:
        if settings.app_env == "production":
            raise RuntimeError(
                "Email configuration is incomplete: " + ", ".join(missing)
            )

        log.info(
            "EMAIL (development, not sent) to=%s subject=%s",
            to,
            subject,
        )
        return

    sender_name, sender_address = parseaddr(settings.email_from)

    if not sender_address or "@" not in sender_address:
        raise ValueError("EMAIL_FROM must contain a valid sender address")

    payload = {
        "sender": {
            "name": sender_name or "PaySplit",
            "email": sender_address,
        },
        "to": [{"email": to}],
        "subject": subject,
        "htmlContent": html,
    }

    response = httpx.post(
        BREVO_EMAIL_URL,
        headers={
            "accept": "application/json",
            "api-key": settings.brevo_api_key,
            "content-type": "application/json",
        },
        json=payload,
        timeout=20.0,
    )

    response.raise_for_status()
