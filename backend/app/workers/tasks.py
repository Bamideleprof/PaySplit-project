import logging
import time

from sqlalchemy.exc import IntegrityError
from app.db.session import SessionLocal
from app.models import User, WebhookEvent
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
    if row.provider == "didit":
        from app.services import kyc_service
        kyc_service.apply_hosted_result(db, registry.get_hosted_provider().parse_webhook(row.payload))
        row.processed = True
        return
    ev = registry.get_payment_provider().parse_webhook(row.payload)
    try:
        if ev.kind == "salary_credit":
            salary_service.process_credit(db, ev)
        elif ev.kind in ("account_assigned", "account_failed"):
            salary_service.apply_assignment(db, ev)
        elif ev.kind in ("transfer_success", "transfer_failed", "transfer_reversed"):
            from sqlalchemy import select
            from app.models import Transaction
            txn = db.scalar(select(Transaction).where(Transaction.provider_reference == ev.reference).with_for_update())
            if txn:
                if ev.kind == "transfer_success":
                    transfer_service.settle(db, txn)
                else:
                    transfer_service.fail(db, txn, ev.reason or "Transfer failed", reversed_=ev.kind == "transfer_reversed")
        row.processed, row.error = True, None
    except Exception as exc:  # keep the error on the event row for inspection, then let the job retry
        db.rollback()
        row = db.get(WebhookEvent, p["event_row_id"])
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