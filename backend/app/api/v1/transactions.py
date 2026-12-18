from datetime import date, datetime, time, timezone

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.core.exceptions import bad_request, not_found
from app.db.session import get_db
from app.models import Beneficiary, Transaction, User, Wallet
from app.schemas.transaction import txn_out
from app.services import statement_service

router = APIRouter(prefix="/transactions", tags=["transactions"])

GROUPS = {"wallet": ["wallet_allocation", "wallet_to_salary"], "beneficiary": ["beneficiary_transfer"], "salary": ["salary_in"]}


def query_for(user_id: int, group="all", status=None, wallet_id=None, beneficiary_id=None, date_from: date | None = None,
              date_to: date | None = None, q: str | None = None):
    stmt = select(Transaction).where(Transaction.user_id == user_id)
    stmt = stmt.where(Transaction.type.notin_(("settlement",)))   # ← ADD THIS LINE
    if group in GROUPS:
        stmt = stmt.where(Transaction.type.in_(GROUPS[group]))
    if status:
        stmt = stmt.where(Transaction.status == status)
    if wallet_id:
        stmt = stmt.where(Transaction.wallet_id == wallet_id)
    if beneficiary_id:
        stmt = stmt.where(Transaction.beneficiary_id == beneficiary_id)
    if date_from:
        stmt = stmt.where(Transaction.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc))
    if date_to:
        stmt = stmt.where(Transaction.created_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Transaction.reference.ilike(like), Transaction.description.ilike(like)))
    return stmt


def names(db: Session, rows):
    wids = {t.wallet_id for t in rows if t.wallet_id}
    bids = {t.beneficiary_id for t in rows if t.beneficiary_id}
    w = {x.id: x.name for x in db.scalars(select(Wallet).where(Wallet.id.in_(wids)))} if wids else {}
    b = {x.id: x.name for x in db.scalars(select(Beneficiary).where(Beneficiary.id.in_(bids)))} if bids else {}
    return w, b


@router.get("")
def list_transactions(group: str = "all", status: str | None = None, wallet_id: int | None = None, beneficiary_id: int | None = None,
                      date_from: date | None = None, date_to: date | None = None, q: str | None = None,
                      page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                      user: User = Depends(get_customer), db: Session = Depends(get_db)):
    stmt = query_for(user.id, group, status, wallet_id, beneficiary_id, date_from, date_to, q)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Transaction.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    w, b = names(db, rows)
    return {"items": [txn_out(t, w.get(t.wallet_id), b.get(t.beneficiary_id)) for t in rows], "total": total, "page": page, "page_size": page_size}


def _owned(db, user, tid) -> Transaction:
    t = db.get(Transaction, tid)
    # Internal settlement rows are hidden; customer reversals remain visible.
    if not t or t.user_id != user.id or t.type in ("settlement",):
        raise not_found("Transaction not found.")
    return t


@router.get("/{tid}")
def detail(tid: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    t = _owned(db, user, tid)
    w, b = names(db, [t])
    return txn_out(t, w.get(t.wallet_id), b.get(t.beneficiary_id))


@router.get("/{tid}/receipt")
def receipt(tid: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    t = _owned(db, user, tid)
    if t.status != "successful":
        raise bad_request("A receipt is only available for successful transactions.", "no_receipt")
    w, b = names(db, [t])
    if t.type == "salary_in":
        src, dst = "Employer (bank transfer)", "Your PaySplit salary account"
    elif t.type == "wallet_allocation":
        src, dst = "Salary account", w.get(t.wallet_id, "Wallet")
    elif t.type == "wallet_to_salary":
        src, dst = w.get(t.wallet_id, "Wallet"), "Salary account"
    else:
        src, dst = "Salary account", b.get(t.beneficiary_id, "Beneficiary")
    pdf = statement_service.receipt_pdf(t, src, dst)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="receipt-{t.reference}.pdf"'})
