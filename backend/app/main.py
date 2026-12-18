import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging

setup_logging()
if settings.app_env.lower() == "production":
    secret = settings.jwt_secret
    placeholder_secrets = {
        "change-me",
        "your-secret-key",
        "secret",
        "password",
    }

    if (
        len(secret.encode("utf-8")) < 32
        or secret.lower() in placeholder_secrets
        or secret.lower().startswith("change-me")
    ):
        raise RuntimeError(
            "Production requires a JWT_SECRET of at least 32 bytes "
            "that is not a placeholder."
        )

    missing_email_settings = [
        name
        for name, value in (
            ("BREVO_API_KEY", settings.brevo_api_key),
            ("EMAIL_FROM", settings.email_from),
        )
        if not value or not value.strip()
    ]
    if missing_email_settings:
        raise RuntimeError(
            "Production requires email configuration: "
            + ", ".join(missing_email_settings)
        )

log = logging.getLogger("paysplit")


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop = threading.Event()
    thread = None
    if settings.worker_in_api:
        from app.workers.runner import loop
        thread = threading.Thread(target=loop, args=(stop,), daemon=True, name="job-runner")
        thread.start()
        log.info("job runner started inside the API process")
    yield
    stop.set()


if settings.sentry_dsn:
    import sentry_sdk
    sentry_sdk.init(dsn=settings.sentry_dsn, send_default_pii=False)

app = FastAPI(title="PaySplit API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(api_router, prefix="/v1")
