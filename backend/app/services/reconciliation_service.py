"""Compares our records with the provider's. Stuck transfers are resolved; mismatches are flagged, never silently fixed."""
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
    stuck = db.scalars(select(Transaction.id).where(
        Transaction.type == S.TX_BENEFICIARY, Transaction.status == S.TX_PENDING,
        Transaction.created_at < now - timedelta(minutes=5)).limit(50)).all()
    for tid in stuck:
        transfer_service.execute(db, tid)
        resolved += 1
    recent = db.scalars(select(Transaction).where(
        Transaction.type == S.TX_BENEFICIARY, Transaction.status == S.TX_SUCCESS,
        Transaction.completed_at > now - timedelta(hours=24)).limit(20)).all()
    for t in recent:
        r = provider.verify_transfer(t.provider_reference)
        if r.status in ("failed", "not_found"):
            mismatches += 1
            audit_service.log(db, "reconciliation.mismatch", None, "transaction", t.id,
                              {"ours": t.status, "provider": r.status, "reference": t.reference})
            log.error("reconciliation mismatch for %s: provider says %s", t.reference, r.status)
    return {"resolved": resolved, "mismatches": mismatches}
