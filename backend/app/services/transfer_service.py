# """Beneficiary payouts. The same provider reference is used on every retry; uncertain outcomes are
# checked with the provider BEFORE anything is re-sent, so a beneficiary can never be paid twice."""
# from datetime import datetime, timezone

# from sqlalchemy import select
# from sqlalchemy.orm import Session

# from app.domain import statuses as S
# from app.models import Beneficiary, SplitAllocation, SplitRun, Transaction, User
# from app.providers import registry
# from app.providers.base import ProviderError
# from app.services import ledger_service as L
# from app.services import notification_service, split_service


# def _sync_allocation(db: Session, txn: Transaction, status: str, reason: str | None = None) -> None:
#     al = db.get(SplitAllocation, txn.allocation_id) if txn.allocation_id else None
#     if al:
#         al.status = status
#         al.reason = reason
#         run = db.get(SplitRun, al.run_id)
#         split_service.refresh_run(db, run)


# def settle(db: Session, txn: Transaction) -> None:
#     if txn.status != S.TX_PENDING:
#         return  # finalised states never regress
#     txn.status, txn.completed_at = S.TX_SUCCESS, datetime.now(timezone.utc)
#     L.post(db, txn, [(L.CLEARING, "debit", txn.amount), (L.POOL, "credit", txn.amount)])
#     _sync_allocation(db, txn, S.AL_SUCCESS)
#     user = db.get(User, txn.user_id)
#     notification_service.notify(db, user, "transfer_success", "Transfer sent", f"{txn.description}: NGN {txn.amount / 100:,.2f} ({txn.reference}).")


# def fail(db: Session, txn: Transaction, reason: str, reversed_: bool = False) -> None:
#     user = db.get(User, txn.user_id)
#     if txn.status == S.TX_PENDING:
#         txn.status, txn.failure_reason, txn.completed_at = S.TX_FAILED, reason[:255], datetime.now(timezone.utc)
#         L.post(db, txn, [(L.CLEARING, "debit", txn.amount), (L.salary_code(txn.user_id), "credit", txn.amount)])  # release
#         _sync_allocation(db, txn, S.AL_FAILED, reason[:255])
#     elif txn.status == S.TX_SUCCESS and reversed_:
#         txn.status, txn.failure_reason = S.TX_REVERSED, "Reversed by the bank"
#         L.post(db, txn, [(L.POOL, "debit", txn.amount), (L.salary_code(txn.user_id), "credit", txn.amount)])
#     else:
#         return
#     notification_service.notify(db, user, "transfer_failed", "Transfer failed",
#                                 f"{txn.description} (NGN {txn.amount / 100:,.2f}) did not go through. The money is back in your salary account.",
#                                 mandatory=True)


# def execute(db: Session, txn_id: int) -> None:
#     txn = db.scalar(select(Transaction).where(Transaction.id == txn_id).with_for_update())
#     if not txn or txn.status != S.TX_PENDING:
#         return
#     provider = registry.get_payment_provider()
#     ref = txn.provider_reference
#     if txn.attempts > 0:  # a previous attempt may have reached the provider: ask first
#         r = provider.verify_transfer(ref)  # ProviderUnavailable propagates, job retries later
#         if r.status == "success":
#             return settle(db, txn)
#         if r.status == "failed":
#             return fail(db, txn, r.reason or "Transfer failed")
#         if r.status == "pending":
#             return  # wait for the webhook or the next reconciliation
#     txn.attempts += 1
#     db.commit()  # count the attempt before the network call
#     bene = db.get(Beneficiary, txn.beneficiary_id)
#     try:
#         r = provider.initiate_transfer(bene.provider_recipient_code, txn.amount, ref, f"PaySplit {txn.reference}")
#     except ProviderError as exc:
#         return fail(db, txn, str(exc))
#     if r.status == "success":
#         settle(db, txn)



"""Beneficiary payouts. The same provider reference is used on every retry; uncertain outcomes are
checked with the provider BEFORE anything is re-sent, so a beneficiary can never be paid twice."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain import statuses as S
from app.models import Beneficiary, SplitAllocation, SplitRun, Transaction, User
from app.providers import registry
from app.providers.base import ProviderError
from app.services import ledger_service as L
from app.services import notification_service, split_service


def _sync_allocation(db: Session, txn: Transaction, status: str, reason: str | None = None) -> None:
    al = db.get(SplitAllocation, txn.allocation_id) if txn.allocation_id else None
    if al:
        al.status = status
        al.reason = reason
        run = db.get(SplitRun, al.run_id)
        split_service.refresh_run(db, run)


def _settle_success(db: Session, txn: Transaction) -> None:
    """Transfer succeeded. Money leaves CLEARING and settles in POOL."""
    settlement_txn = Transaction(
        reference=L.new_reference("SETTLE"),
        user_id=txn.user_id,
        type="settlement",
        status=S.TX_SUCCESS,
        amount_kobo=txn.amount_kobo,
        description=f"Settlement for {txn.reference}",
        idempotency_key=f"settle:{txn.id}"
    )
    db.add(settlement_txn)
    db.flush()
    
    # Move from CLEARING to POOL
    L.post(db, settlement_txn, [
        (L.CLEARING, "debit", txn.amount_kobo),
        (L.POOL, "credit", txn.amount_kobo)
    ])


def _settle_failure(db: Session, txn: Transaction) -> None:
    """Transfer failed. Money leaves CLEARING and goes back to the user's salary."""
    reversal_txn = Transaction(
        reference=L.new_reference("REVERSAL"),
        user_id=txn.user_id,
        type="reversal",
        status=S.TX_SUCCESS,
        amount_kobo=txn.amount_kobo,
        description=f"Failed transfer reversal: {txn.reference}",
        idempotency_key=f"reversal:{txn.id}"
    )
    db.add(reversal_txn)
    db.flush()
    
    # Move from CLEARING back to SALARY
    L.post(db, reversal_txn, [
        (L.CLEARING, "debit", txn.amount_kobo),
        (L.salary_code(txn.user_id), "credit", txn.amount_kobo)
    ])


def _settle_reversal(db: Session, txn: Transaction) -> None:
    """A previously successful transfer was reversed by the bank. Money leaves POOL and goes back to SALARY."""
    reversal_txn = Transaction(
        reference=L.new_reference("REVERSAL"),
        user_id=txn.user_id,
        type="reversal",
        status=S.TX_SUCCESS,
        amount_kobo=txn.amount_kobo,
        description=f"Bank reversal: {txn.reference}",
        idempotency_key=f"reversal-bank:{txn.id}"
    )
    db.add(reversal_txn)
    db.flush()
    
    L.post(db, reversal_txn, [
        (L.POOL, "debit", txn.amount_kobo),
        (L.salary_code(txn.user_id), "credit", txn.amount_kobo)
    ])


def settle(db: Session, txn: Transaction) -> None:
    if txn.status != S.TX_PENDING:
        return  # finalised states never regress
    
    _settle_success(db, txn)
    txn.status, txn.completed_at = S.TX_SUCCESS, datetime.now(timezone.utc)
    _sync_allocation(db, txn, S.AL_SUCCESS)
    
    user = db.get(User, txn.user_id)
    notification_service.notify(db, user, "transfer_success", "Transfer sent", f"{txn.description}: NGN {txn.amount_kobo / 100:,.2f} ({txn.reference}).")


def fail(db: Session, txn: Transaction, reason: str, reversed_: bool = False) -> None:
    user = db.get(User, txn.user_id)
    
    if txn.status == S.TX_PENDING:
        _settle_failure(db, txn)
        txn.status, txn.failure_reason, txn.completed_at = S.TX_FAILED, reason[:255], datetime.now(timezone.utc)
        _sync_allocation(db, txn, S.AL_FAILED, reason[:255])
        
    elif txn.status == S.TX_SUCCESS and reversed_:
        _settle_reversal(db, txn)
        txn.status, txn.failure_reason = S.TX_REVERSED, "Reversed by the bank"
    else:
        return
        
    notification_service.notify(db, user, "transfer_failed", "Transfer failed",
                                f"{txn.description} (NGN {txn.amount_kobo / 100:,.2f}) did not go through. The money is back in your salary account.",
                                mandatory=True)


def execute(db: Session, txn_id: int) -> None:
    txn = db.scalar(select(Transaction).where(Transaction.id == txn_id).with_for_update())
    if not txn or txn.status != S.TX_PENDING:
        return
    
    provider = registry.get_payment_provider()
    ref = txn.provider_reference
    
    if txn.attempts > 0:  # a previous attempt may have reached the provider: ask first
        r = provider.verify_transfer(ref)  # ProviderUnavailable propagates, job retries later
        if r.status == "success":
            return settle(db, txn)
        if r.status == "failed":
            return fail(db, txn, r.reason or "Transfer failed")
        if r.status == "pending":
            return  # wait for the webhook or the next reconciliation
            
    txn.attempts += 1
    db.commit()  # count the attempt before the network call
    
    bene = db.get(Beneficiary, txn.beneficiary_id)
    try:
        r = provider.initiate_transfer(bene.provider_recipient_code, txn.amount_kobo, ref, f"PaySplit {txn.reference}")
    except ProviderError as exc:
        return fail(db, txn, str(exc))
        
    if r.status == "success":
        settle(db, txn)
    elif r.status == "failed":
        fail(db, txn, r.reason or "Provider rejected transfer")