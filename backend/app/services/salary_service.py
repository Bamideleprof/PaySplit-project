import calendar
from contextlib import contextmanager
from datetime import date

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import engine
from app.domain import statuses as S
from app.models import AdminPayin, SalaryAccount, Transaction, User
from app.providers import registry
from app.providers.base import ProviderError, ProviderUnavailable, WebhookEventData
from app.services import ledger_service as L
from app.services import notification_service
from app.workers import queue


def get_account(db: Session, user_id: int) -> SalaryAccount | None:
    return db.scalar(select(SalaryAccount).where(SalaryAccount.user_id == user_id))


@contextmanager
def salary_user_lock(db: Session, user_id: int):
    """Serialize salary-account operations across API and worker processes."""
    if db.get_bind().dialect.name != "postgresql":
        yield
        return

    # Use a dedicated connection so db.commit() cannot release this lock.
    with engine.connect() as lock_connection:
        lock_params = {
            "namespace": "paysplit.salary.user",
            "user_id": user_id,
        }
        lock_connection.execute(
            text("SELECT pg_advisory_lock(hashtext(:namespace), :user_id)"),
            lock_params,
        )
        try:
            yield
        finally:
            lock_connection.execute(
                text("SELECT pg_advisory_unlock(hashtext(:namespace), :user_id)"),
                lock_params,
            )
            lock_connection.commit()


def provision(db: Session, user: User) -> SalaryAccount:
    """Provision a salary account under a lock shared by API and workers."""
    with salary_user_lock(db, user.id):
        return _provision_locked(db, user)


def _provision_locked(db: Session, user: User) -> SalaryAccount:
    """Provision without repeating an uncertain dedicated-account request."""
    if user.kyc_status != S.KYC_APPROVED:
        raise PermissionError("KYC not approved")

    acct = get_account(db, user.id)
    if not acct:
        acct = SalaryAccount(user_id=user.id, status="pending")
        db.add(acct)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()

    acct = db.scalar(
        select(SalaryAccount)
        .where(SalaryAccount.user_id == user.id)
        .with_for_update()
    )
    if not acct:
        raise RuntimeError("Salary account row could not be created or loaded")

    if acct.status == "active":
        return acct

    provider = registry.get_payment_provider()

    if not acct.provider_customer_code:
        customer = provider.get_or_create_customer(
            user.email,
            user.first_name,
            user.last_name,
            user.phone,
        )
        acct.provider_customer_code = customer["customer_code"]
        acct.status = "pending"
        db.commit()

    customer_code = acct.provider_customer_code
    info = provider.get_dedicated_account(customer_code)

    if info.status != "active" and not acct.dedicated_account_requested:
        acct.dedicated_account_requested = True
        db.commit()
        try:
            info = provider.create_dedicated_account(customer_code)
        except ProviderError:
            acct.dedicated_account_requested = False
            db.commit()
            raise
    if info.status == "active":
        acct.provider_customer_code = info.customer_code
        acct.status = "active"
        acct.account_number = info.account_number
        acct.account_name = info.account_name or user.full_name
        acct.bank_name = info.bank_name

        notification_service.notify(
            db,
            user,
            "account_ready",
            "Your salary account is ready",
            f"Send your salary to {acct.account_number} ({acct.bank_name}).",
        )
    else:
        acct.status = "pending"

    db.flush()
    return acct


def process_credit(db: Session, ev: WebhookEventData) -> Transaction | None:
    """A confirmed pay-in. Records salary once per provider reference, then queues the auto split."""
    acct = (
        db.scalar(
            select(SalaryAccount).where(
                SalaryAccount.account_number == ev.account_number
            )
        )
        if ev.account_number
        else None
    )

    if (
        not acct
        or acct.status != "active"
        or ev.amount <= 0
        or not ev.reference
        or not ev.customer_code
        or acct.provider_customer_code != ev.customer_code
    ):
        raise ValueError(
            f"Invalid salary credit account, customer or amount (ref {ev.reference})"
        )

    user = db.get(User, acct.user_id)

    if not user or not user.is_active:
        raise ValueError(
            f"Salary account owner is missing or inactive (ref {ev.reference})"
        )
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

    # A DVA webhook identifies the salary account and credit, not the
    # particular admin pay-in request. A same-user/same-amount match is
    # therefore only a candidate and must never automatically confirm a
    # request.
    pending_payins = db.scalars(
        select(AdminPayin)
        .where(
            AdminPayin.user_id == user.id,
            AdminPayin.amount_kobo == ev.amount,
            AdminPayin.status == "pending",
        )
        .order_by(AdminPayin.id.asc())
        .with_for_update()
    ).all()

    if len(pending_payins) == 1:
        payin = pending_payins[0]
        payin.status = "review_required"
        payin.candidate_provider_reference = ev.reference

    elif len(pending_payins) > 1:
        # One credit could correspond to any of these requests.
        # Preserve the candidate reference for manual reconciliation.
        for payin in pending_payins:
            payin.status = "ambiguous"
            payin.candidate_provider_reference = ev.reference

    L.post(db, txn, [(L.POOL, "debit", ev.amount), (L.salary_code(user.id), "credit", ev.amount)])
    notification_service.notify(
        db, user, "salary_received", "Salary received",
        f"We received NGN {ev.amount / 100:,.2f} in your salary account. Reference: {ev.reference}.",
        dedupe_key=f"salary_received:{txn.id}",
    )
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
