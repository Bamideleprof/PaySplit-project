import os

# Must be set before the app is imported.
os.environ.update(DATABASE_URL=os.environ.get("TEST_DATABASE_URL", "sqlite:///./test.db"), JWT_SECRET="test-secret", PAYSTACK_SECRET_KEY="sk_test_x",
                  DIDIT_WEBHOOK_SECRET="didit-secret", RATE_LIMIT_ENABLED="false", WORKER_IN_API="false", APP_ENV="test")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app
from app.providers import registry
from app.providers.base import IdentityResult, LivenessResult, SalaryAccountInfo, TransferResult
from app.providers.didit import DiditProvider
from app.providers.paystack import PaystackProvider
from app.services import email_service
from app.workers import runner


if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _connect(dbapi_conn, _):  # make SAVEPOINTs work on SQLite
        dbapi_conn.isolation_level = None

    @event.listens_for(engine, "begin")
    def _begin(conn):
        conn.exec_driver_sql("BEGIN")


class FakePaystack(PaystackProvider):
    """Real webhook parsing and signature checks; network calls replaced by recordable fakes (tests only)."""

    def __init__(self):
        self.sent: dict[str, int] = {}
        self.fail_with = None  # exception to raise on initiate
        self.counter = 0

    def list_banks(self): return [{"name": "Test Bank", "code": "001"}]
    def resolve_account(self, account_number, bank_code): return "ADA OBI"
    def create_transfer_recipient(self, name, account_number, bank_code):
        self.counter += 1
        return f"RCP_{self.counter}"
    def create_salary_account(self, email, first_name, last_name, phone):
        return SalaryAccountInfo("CUS_1", "active", "1029384756", f"{first_name} {last_name}", "Test Bank")
    def initiate_transfer(self, recipient_code, amount_kobo, reference, reason):
        if self.fail_with:
            exc, self.fail_with = self.fail_with, None
            raise exc
        self.sent[reference] = amount_kobo
        return TransferResult("success", reference)
    def verify_transfer(self, reference):
        return TransferResult("success", reference) if reference in self.sent else TransferResult("not_found")


class FakeDidit(DiditProvider):
    """Real signature checks and parsing; only the outbound session call is faked (tests only)."""
    def start_session(self, user_ref, callback_url):
        return "SESSION-1", "https://verify.didit.me/session/abc"


class FakeDojah:
    name = "dojah"
    def lookup_identity(self, id_type, number): return IdentityResult(True, "Ada", "Obi", "ref1")
    def verify_liveness(self, id_type, number, selfie): return LivenessResult(True, confidence=99)


@pytest.fixture()
def env(monkeypatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    pay = FakePaystack()
    registry.set_payment_provider(pay)
    registry.set_verification_provider("nigeria", FakeDojah())
    registry.set_hosted_provider(FakeDidit())
    emails: list[dict] = []
    monkeypatch.setattr(email_service, "send_email", lambda to, subject, html: emails.append({"to": to, "subject": subject, "html": html}))
    client = TestClient(app)

    class Env:
        pass
    e = Env()
    e.client, e.pay, e.emails = client, pay, emails
    e.drain = lambda: runner.drain()
    yield e
    registry.set_payment_provider(None)
    registry.set_verification_provider("nigeria", None)
    registry.set_hosted_provider(None)


@pytest.fixture()
def db():
    with SessionLocal() as s:
        yield s
