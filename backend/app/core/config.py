from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg2://paysplit:paysplit@localhost:5432/paysplit"
    direct_database_url: str | None = None
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 12
    cors_origins: list[str] = ["http://localhost:5173"]
    public_api_url: str = "http://localhost:8000"

    paystack_secret_key: str = ""
    paystack_base_url: str = "https://api.paystack.co"
    paystack_preferred_bank: str = "test-bank"

    dojah_app_id: str = ""
    dojah_secret_key: str = ""
    dojah_base_url: str = "https://sandbox.dojah.io"

    didit_api_key: str = ""
    didit_webhook_secret: str = ""
    didit_workflow_id: str = ""
    didit_base_url: str = "https://verification.didit.me/v3"
    frontend_url: str = "http://localhost:5173"

    resend_api_key: str = ""
    email_from: str = "PaySplit <onboarding@resend.dev>"
    sentry_dsn: str = ""

    admin_seed_email: str = ""
    admin_seed_password: str = ""

    otp_ttl_minutes: int = 10
    otp_max_attempts: int = 5
    rate_limit_enabled: bool = True
    worker_in_api: bool = True  # run the job loop inside the API process (free hosts without workers)


settings = Settings()
