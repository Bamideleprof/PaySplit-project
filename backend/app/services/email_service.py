import logging

import httpx

from app.core.config import settings

log = logging.getLogger("paysplit.email")


def send_email(to: str, subject: str, html: str) -> None:
    """Sends through Resend. With no key configured (local dev only) the message is logged instead."""
    if not settings.resend_api_key:
        if settings.app_env == "production":
            raise RuntimeError("RESEND_API_KEY is not set")
        log.info("EMAIL (dev, not sent) to=%s subject=%s body=%s", to, subject, html)
        return
    resp = httpx.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {settings.resend_api_key}"},
        json={"from": settings.email_from, "to": [to], "subject": subject, "html": html},
        timeout=20,
    )
    resp.raise_for_status()
