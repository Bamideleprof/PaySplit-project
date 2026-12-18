import logging
import time

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.db.session import SessionLocal
from app.models import SalaryAccount, User, WebhookEvent
from app.providers import registry
from app.services import email_service, reconciliation_service, salary_service, split_service, transfer_service
from app.workers import queue

log = logging.getLogger("paysplit.tasks")


def t_send_email(db, p):
    email_service.send_email(p["to"], p["subject"], p["html"])


def t_provision(db, p):
    user = db.get(User, p["user_id"])
    if user and user.kyc_status == "approved":
        salary_service.provision(db, user)



def t_handle_webhook(db, p):
    row = db.get(WebhookEvent, p["event_row_id"])

    if not row or row.processed:
        return

    try:
        # Handle Didit KYC webhooks
        if row.provider == "didit":
            from app.services import kyc_service

            ev = registry.get_hosted_provider().parse_webhook(row.payload)
            kyc_service.apply_hosted_result(db, ev)

            row.processed = True
            row.error = None
            return

        # Never reinterpret queued events from a different payment provider.
        if row.provider != "paystack":
            raise ValueError(
                f"Unsupported payment webhook provider: {row.provider}"
            )

        ev = registry.get_payment_provider().parse_webhook(row.payload)

        if ev.kind == "salary_credit":
            data = row.payload.get("data") or {}
            if data.get("status") != "success":
                raise ValueError("Salary credit webhook is not successful")
            if str(data.get("currency", "")).upper() != "NGN":
                raise ValueError("Salary credit webhook currency is not NGN")

            account_user_id = db.scalar(
                select(SalaryAccount.user_id).where(
                    SalaryAccount.account_number == ev.account_number
                )
            )

            if account_user_id is None:
                salary_service.process_credit(db, ev)
            else:
                with salary_service.salary_user_lock(db, account_user_id):
                    salary_service.process_credit(db, ev)
                    row.processed = True
                    row.error = None
                    db.commit()
                return

        elif ev.kind in (
            "transfer_success",
            "transfer_failed",
            "transfer_reversed",
        ):
            from app.models import Transaction

            if not ev.reference:
                raise ValueError(
                    "Transfer webhook has no provider reference"
                )

            txn = db.scalar(
                select(Transaction)
                .where(Transaction.provider_reference == ev.reference)
                .with_for_update()
            )

            if not txn:
                raise ValueError(
                    f"No transaction found for transfer {ev.reference}"
                )

            if ev.amount != txn.amount_kobo:
                raise ValueError(
                    f"Transfer amount mismatch for {ev.reference}: "
                    f"expected {txn.amount_kobo}, received {ev.amount}"
                )

            if ev.kind == "transfer_success":
                transfer_service.settle(db, txn)
            else:
                transfer_service.fail(
                    db,
                    txn,
                    ev.reason or "Transfer failed",
                    reversed_=ev.kind == "transfer_reversed",
                )

        # Mark successfully handled or intentionally ignored events
        row.processed = True
        row.error = None

    except Exception as exc:
        # Preserve the event error while allowing the job to retry
        db.rollback()

        row = db.get(WebhookEvent, p["event_row_id"])

        if row:
            row.error = str(exc)[:500]
            db.commit()

        raise


def t_auto_split(db, p):
    split_service.auto_split(db, p["transaction_id"])


def t_execute_transfer(db, p):
    transfer_service.execute(db, p["transaction_id"])


def t_reconcile(db, p):
    reconciliation_service.reconcile(db)


HANDLERS = {
    "send_email": t_send_email, "provision_salary_account": t_provision, "handle_webhook": t_handle_webhook,
    "auto_split": t_auto_split, "execute_transfer": t_execute_transfer, "reconcile": t_reconcile,
}


def schedule_periodic() -> None:
    with SessionLocal() as db:
        try:
            queue.enqueue(db, "reconcile", {}, unique_key=f"reconcile:{int(time.time() // 300)}")
            db.commit()
        except IntegrityError:
            db.rollback() # Job already exists for this window, safe to ignore