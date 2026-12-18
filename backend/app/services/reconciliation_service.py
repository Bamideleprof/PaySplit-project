
"""Compares our records with the provider's. Reconciliation verifies outcomes;
it never initiates a new transfer.
"""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain import statuses as S
from app.models import Transaction
from app.providers import registry
from app.services import audit_service, transfer_service

log = logging.getLogger("paysplit.reconcile")


def reconcile(db: Session) -> dict:
    provider = registry.get_payment_provider()
    now = datetime.now(timezone.utc)
    resolved = mismatches = 0
    salary_webhooks_requeued = 0

    # Only inspect old pending transfers that have actually been attempted.
    stuck_ids = db.scalars(
        select(Transaction.id)
        .where(
            Transaction.type == S.TX_BENEFICIARY,
            Transaction.status == S.TX_PENDING,
            Transaction.attempts > 0,
            Transaction.created_at < now - timedelta(minutes=5),
        )
        .order_by(Transaction.created_at)
        .limit(50)
    ).all()

    for tid in stuck_ids:
        txn = db.scalar(
            select(Transaction)
            .where(
                Transaction.id == tid,
                Transaction.status == S.TX_PENDING,
            )
            .with_for_update(skip_locked=True)
        )
        if not txn or not txn.provider_reference:
            continue

        result = provider.verify_transfer(txn.provider_reference)

        if result.status == "success":
            transfer_service.settle(db, txn)
            resolved += 1

        elif result.status == "failed":
            transfer_service.fail(
                db,
                txn,
                result.reason or "Provider confirmed transfer failure",
            )
            resolved += 1

        # "pending" and "not_found" are deliberately left untouched.
        # The normal transfer job owns any retry or re-send.

    # Verify recent successful transfers for discrepancies.
    recent = db.scalars(
        select(Transaction)
        .where(
            Transaction.type == S.TX_BENEFICIARY,
            Transaction.status == S.TX_SUCCESS,
            Transaction.completed_at > now - timedelta(hours=24),
        )
        .order_by(Transaction.completed_at.desc())
        .limit(20)
    ).all()

    for txn in recent:
        if not txn.provider_reference:
            continue

        result = provider.verify_transfer(txn.provider_reference)

        if result.status in ("failed", "not_found"):
            mismatches += 1
            audit_service.log(
                db,
                "reconciliation.mismatch",
                None,
                "transaction",
                txn.id,
                {
                    "ours": txn.status,
                    "provider": result.status,
                    "reference": txn.reference,
                },
            )
            log.error(
                "reconciliation mismatch for %s: provider says %s",
                txn.reference,
                result.status,
            )

    return {
        "resolved": resolved,
        "mismatches": mismatches,
        "salary_webhooks_requeued": salary_webhooks_requeued,
    }
