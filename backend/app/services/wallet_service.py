from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import bad_request, conflict, not_found
from app.domain import statuses as S
from app.models import Rule, Transaction, User, Wallet
from app.services import kyc_service
from app.services import ledger_service as L
from app.services import notification_service

WALLET_CATEGORIES = ["Savings", "Emergency", "Rent", "Bills", "Education", "Travel", "Investment", "Other"]


def get_owned(db: Session, user: User, wallet_id: int) -> Wallet:
    w = db.get(Wallet, wallet_id)
    if not w or w.user_id != user.id or w.archived:
        raise not_found("Wallet not found.")
    return w


def balance(db: Session, wallet: Wallet) -> int:
    return L.balance(db, L.wallet_code(wallet.user_id, wallet.id))


def _sum(db: Session, wallet_id: int, type_: str) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(Transaction.amount_kobo), 0)).where(
        Transaction.wallet_id == wallet_id, Transaction.type == type_, Transaction.status == S.TX_SUCCESS)) or 0)


def stats(db: Session, wallet: Wallet) -> dict:
    return {"balance": balance(db, wallet), "total_allocated": _sum(db, wallet.id, S.TX_WALLET_ALLOC),
            "total_moved_back": _sum(db, wallet.id, S.TX_WALLET_BACK)}


def create(db: Session, user: User, name: str, category: str, target: int | None, description: str | None, accent: str) -> Wallet:
    if category not in WALLET_CATEGORIES:
        raise bad_request("Choose a valid category.")
    if target is not None and target <= 0:
        raise bad_request("Target must be greater than zero.")
    w = Wallet(user_id=user.id, name=name.strip(), category=category, target_amount=target, description=description, accent_color=accent)
    db.add(w)
    db.flush()
    return w


def delete(db: Session, user: User, wallet: Wallet) -> None:
    if balance(db, wallet) != 0:
        raise conflict("Move the money in this wallet back to your salary account before removing it.", "wallet_not_empty")
    if db.scalar(select(Rule.id).where(Rule.wallet_id == wallet.id)):
        raise conflict("Delete this wallet's split rule first.", "rule_exists")
    wallet.archived = True  # history stays


def move_to_salary(db: Session, user: User, wallet: Wallet, amount: int, key: str) -> Transaction:
    kyc_service.require_approved(user)
    if amount <= 0:
        raise bad_request("Enter an amount greater than zero.")
    idem = f"move:{user.id}:{key}"
    existing = db.scalar(select(Transaction).where(Transaction.idempotency_key == idem))
    if existing:
        return existing  # duplicate request: never move the funds twice
    if amount > balance(db, wallet):
        raise bad_request("That is more than the available balance in this wallet.", "insufficient_funds")
    txn = Transaction(reference=L.new_reference("MOV"), user_id=user.id, type=S.TX_WALLET_BACK, status=S.TX_SUCCESS, amount_kobo=amount,
                      description=f"Moved from {wallet.name} to salary account", category=wallet.category, wallet_id=wallet.id,
                      idempotency_key=idem)
    try:
        with db.begin_nested():
            db.add(txn)
            db.flush()
    except IntegrityError:
        return db.scalar(select(Transaction).where(Transaction.idempotency_key == idem))
    try:
        L.post(db, txn, [(L.wallet_code(user.id, wallet.id), "debit", amount), (L.salary_code(user.id), "credit", amount)])
    except L.InsufficientFunds:
        raise bad_request("That is more than the available balance in this wallet.", "insufficient_funds")
    from datetime import datetime, timezone
    txn.completed_at = datetime.now(timezone.utc)
    notification_service.notify(
        db, user, "wallet_move", "Money moved to salary account",
        f"NGN {amount / 100:,.2f} was debited from your {wallet.name} wallet and credited to your salary account. Reference: {txn.reference}.",
        dedupe_key=f"wallet_move:{txn.id}",
    )
    return txn
