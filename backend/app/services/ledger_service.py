"""Double-entry posting and derived balances. Entries are only ever inserted."""
import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.ledger_rules import Line, validate_journal
from app.models import LedgerAccount, LedgerEntry, Transaction

POOL = "SYSTEM:PROVIDER_POOL"
CLEARING = "SYSTEM:PAYOUT_CLEARING"
FEES = "SYSTEM:FEES"


class InsufficientFunds(Exception):
    pass


def salary_code(user_id: int) -> str:
    return f"USER:{user_id}:SALARY"


def wallet_code(user_id: int, wallet_id: int) -> str:
    return f"USER:{user_id}:WALLET:{wallet_id}"



def get_account(db: Session, code: str, lock: bool = False) -> LedgerAccount:
    q = select(LedgerAccount).where(LedgerAccount.code == code)
    if lock:
        q = q.with_for_update()

    acct = db.scalar(q)
    if acct:
        return acct

    parts = code.split(":")
    kind = (
        "system"
        if parts[0] == "SYSTEM"
        else ("wallet" if len(parts) == 4 else "salary")
    )

    try:
        with db.begin_nested():
            acct = LedgerAccount(
                code=code,
                kind=kind,
                user_id=int(parts[1]) if parts[0] == "USER" else None,
                wallet_id=int(parts[3]) if len(parts) == 4 else None,
            )
            db.add(acct)
            db.flush()

    except IntegrityError:
        q = select(LedgerAccount).where(LedgerAccount.code == code)
        if lock:
            q = q.with_for_update()
        acct = db.scalar(q)

    if acct is None:
        raise RuntimeError(f"Could not create or retrieve ledger account: {code}")

    return acct


def balance(db: Session, code: str) -> int:
    """User accounts hold the user's money (credits - debits). The provider pool is an asset (debits - credits)."""
    acct = db.scalar(select(LedgerAccount).where(LedgerAccount.code == code))
    if not acct:
        return 0
    rows = dict(db.execute(
        select(LedgerEntry.direction, func.coalesce(func.sum(LedgerEntry.amount_kobo), 0))
        .where(LedgerEntry.account_id == acct.id).group_by(LedgerEntry.direction)
    ).all())
    debits, credits = int(rows.get("debit", 0)), int(rows.get("credit", 0))
    return debits - credits if code == POOL else credits - debits


def post(db: Session, txn: Transaction, lines: list[Line]) -> None:
    """
    Posts one balanced journal under `txn`. Rejects if the journal doesn't balance
    or if any user account would go negative. Idempotent: re-posting is a no-op.
    """
    # 0. Lock the transaction first to serialize concurrent postings.
    if txn.id is None:
        db.flush()

    locked_txn = db.scalar(
        select(Transaction.id)
        .where(Transaction.id == txn.id)
        .with_for_update()
    )

    if locked_txn is None:
        raise ValueError("Cannot post ledger entries for an unsaved transaction")

    # Check idempotency only AFTER acquiring the transaction lock.
    existing = db.scalar(
        select(LedgerEntry.id)
        .where(LedgerEntry.transaction_id == txn.id)
        .limit(1)
    )

    if existing is not None:
        return

    # 1. Balance check
    validate_journal(lines)

    # 2. Lock accounts in a stable order to prevent deadlocks
    accounts: dict[str, LedgerAccount] = {}
    for code, _, _ in sorted(lines, key=lambda l: l[0]):
        accounts[code] = get_account(db, code, lock=True)

    # 3. Compute net per-account changes (credit = +, debit = -)
    net: dict[str, int] = {}
    for code, direction, amount in lines:
        net[code] = net.get(code, 0) + (amount if direction == "credit" else -amount)

    # 4. Reject overdrafts on non-system accounts
    for code, delta in net.items():
        if not code.startswith("SYSTEM:") and delta < 0:
            current = balance(db, code)
            if current + delta < 0:
                raise InsufficientFunds(
                    f"Insufficient funds in {code}: balance={current}, delta={delta}"
                )

    # 5. Write immutable lines
    for code, direction, amount in lines:
        db.add(
            LedgerEntry(
                transaction_id=txn.id,
                account_id=accounts[code].id,
                direction=direction,
                amount_kobo=amount,
            )
        )
    db.flush()


def new_reference(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"