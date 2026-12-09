import calendar
import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain import statuses as S
from app.models import SalaryAccount, Transaction, User
from app.providers import registry
from app.providers.base import WebhookEventData
from app.services import ledger_service as L
from app.services import notification_service
from app.workers import queue

log = logging.getLogger("paysplit.salary")


def get_account(db: Session, user_id: int) -> SalaryAccount | None:
    return db.scalar(select(SalaryAccount).where(SalaryAccount.user_id == user_id))


def provision(db: Session, user: User) -> SalaryAccount:
    """Creates the dedicated virtual account. Only after KYC approval. Safe to call repeatedly."""
    acct = get_account(db, user.id)
    if acct and acct.status == "active":
        return acct
    if user.kyc_status != S.KYC_APPROVED:
        raise PermissionError("KYC not approved")
    info = registry.get_payment_provider().create_salary_account(user.email, user.first_name, user.last_name, user.phone)
    if not acct:
        acct = SalaryAccount(user_id=user.id)
        db.add(acct)
    acct.provider_customer_code = info.customer_code
    acct.status = info.status
    if info.status == "active":
        acct.account_number, acct.account_name, acct.bank_name = info.account_number, info.account_name or user.full_name, info.bank_name
        notification_service.notify(db, user, "account_ready", "Your salary account is ready",
                                    f"Send your salary to {acct.account_number} ({acct.bank_name}).")
    db.flush()
    return acct


def apply_assignment(db: Session, ev: WebhookEventData) -> None:
    acct = db.scalar(select(SalaryAccount).where(SalaryAccount.provider_customer_code == ev.customer_code))
    if not acct:
        return
    if ev.kind == "account_failed":
        acct.status = "failed"
        return
    acct.status, acct.account_number, acct.bank_name = "active", ev.account_number, ev.bank_name
    user = db.get(User, acct.user_id)
    acct.account_name = ev.account_name or user.full_name
    notification_service.notify(db, user, "account_ready", "Your salary account is ready",
                                f"Send your salary to {acct.account_number} ({acct.bank_name}).")


def process_credit(db: Session, ev: WebhookEventData) -> Transaction | None:
    """A confirmed pay-in. Records salary once per provider reference, then queues the auto split."""
    acct = db.scalar(select(SalaryAccount).where(SalaryAccount.account_number == ev.account_number)) if ev.account_number else None
    if not acct or ev.amount <= 0:
        raise ValueError(f"Credit for unknown account or invalid amount (ref {ev.reference})")
    user = db.get(User, acct.user_id)
    key = f"salary:{ev.reference}"
    if db.scalar(select(Transaction.id).where(Transaction.idempotency_key == key)):
        return None  # duplicate notification: no second record, no second split
    txn = Transaction(reference=L.new_reference("SAL"), user_id=user.id, type=S.TX_SALARY_IN, status=S.TX_SUCCESS, amount_kobo=ev.amount,
                      description="Salary received", category="Salary", idempotency_key=key, provider_reference=ev.reference)
    try:
        with db.begin_nested():
            db.add(txn)
            db.flush()
    except IntegrityError:
        return None
    L.post(db, txn, [(L.POOL, "debit", ev.amount), (L.salary_code(user.id), "credit", ev.amount)])
    notification_service.notify(db, user, "salary_received", "Salary received", f"We received NGN {ev.amount / 100:,.2f} in your salary account.")
    queue.enqueue(db, "auto_split", {"transaction_id": txn.id}, unique_key=f"autosplit:{txn.id}")
    return txn


def next_expected_date(payday: int | None, today: date | None = None) -> date | None:
    """The user's estimated next payday. Clamped to the last day of short months. Never a confirmation of receipt."""
    if not payday:
        return None
    today = today or date.today()
    def clamp(y: int, m: int) -> date:
        return date(y, m, min(payday, calendar.monthrange(y, m)[1]))
    this = clamp(today.year, today.month)
    if this >= today:
        return this
    y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return clamp(y, m)
