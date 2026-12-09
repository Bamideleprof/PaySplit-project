import uuid

from fastapi import APIRouter, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.db.session import get_db
from app.domain.money import naira_to_kobo
from app.models import Rule, User, Wallet
from app.schemas.transaction import txn_out
from app.schemas.wallet import MoveIn, WalletIn, wallet_out
from app.services import audit_service, wallet_service

router = APIRouter(prefix="/wallets", tags=["wallets"])


def _out(db, w):
    rule = db.scalar(select(Rule).where(Rule.wallet_id == w.id))
    return wallet_out(w, wallet_service.stats(db, w), rule)


@router.get("")
def list_wallets(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    ws = db.scalars(select(Wallet).where(Wallet.user_id == user.id, Wallet.archived.is_(False)).order_by(Wallet.id)).all()
    return [_out(db, w) for w in ws]


@router.get("/categories")
def categories():
    return wallet_service.WALLET_CATEGORIES


@router.post("", status_code=201)
def create_wallet(body: WalletIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    target = naira_to_kobo(body.target_amount) if body.target_amount else None
    w = wallet_service.create(db, user, body.name, body.category, target, body.description, body.accent_color)
    db.commit()
    return _out(db, w)


@router.get("/{wallet_id}")
def get_wallet(wallet_id: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    return _out(db, wallet_service.get_owned(db, user, wallet_id))


@router.put("/{wallet_id}")
def update_wallet(wallet_id: int, body: WalletIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    w = wallet_service.get_owned(db, user, wallet_id)
    w.name, w.category, w.description, w.accent_color = body.name.strip(), body.category, body.description, body.accent_color
    w.target_amount = naira_to_kobo(body.target_amount) if body.target_amount else None
    db.commit()
    return _out(db, w)


@router.delete("/{wallet_id}", status_code=204)
def delete_wallet(wallet_id: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    w = wallet_service.get_owned(db, user, wallet_id)
    wallet_service.delete(db, user, w)
    audit_service.log(db, "wallet.removed", user.id, "wallet", w.id)
    db.commit()


@router.post("/{wallet_id}/move-to-salary")
def move(wallet_id: int, body: MoveIn, user: User = Depends(get_customer), db: Session = Depends(get_db),
         idempotency_key: str | None = Header(default=None)):
    w = wallet_service.get_owned(db, user, wallet_id)
    txn = wallet_service.move_to_salary(db, user, w, naira_to_kobo(body.amount), idempotency_key or uuid.uuid4().hex)
    audit_service.log(db, "wallet.move_to_salary", user.id, "wallet", w.id, {"amount": txn.amount_kobo})
    db.commit()
    return txn_out(txn, w.name)
