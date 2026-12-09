from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models import Beneficiary, Rule, User
from app.providers import registry
from app.providers.base import ProviderError, ProviderUnavailable
from app.schemas.beneficiary import BeneficiaryIn, ResolveIn, beneficiary_out
from app.services import audit_service, beneficiary_service

router = APIRouter(prefix="/beneficiaries", tags=["beneficiaries"])


@router.get("/banks")
def banks(user: User = Depends(get_customer)):
    try:
        return registry.get_payment_provider().list_banks()
    except (ProviderUnavailable, ProviderError) as exc:
        raise AppError(503, f"Bank list unavailable: {exc}", "provider_unavailable")


@router.get("/categories")
def categories():
    return beneficiary_service.BENEFICIARY_CATEGORIES


@router.post("/resolve")
def resolve(body: ResolveIn, user: User = Depends(get_customer)):
    return {"account_name": beneficiary_service.resolve(body.account_number, body.bank_code)}


@router.get("")
def list_beneficiaries(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    rows = db.scalars(select(Beneficiary).where(Beneficiary.user_id == user.id, Beneficiary.removed.is_(False)).order_by(Beneficiary.id)).all()
    return [beneficiary_out(b, db.scalar(select(Rule).where(Rule.beneficiary_id == b.id))) for b in rows]


@router.post("", status_code=201)
def create(body: BeneficiaryIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    b = beneficiary_service.create(db, user, body.bank_code, body.bank_name, body.account_number, body.category, body.narration)
    audit_service.log(db, "beneficiary.created", user.id, "beneficiary", b.id)
    db.commit()
    return beneficiary_out(b)


@router.get("/{bid}")
def detail(bid: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    b = beneficiary_service.get_owned(db, user, bid)
    return beneficiary_out(b, db.scalar(select(Rule).where(Rule.beneficiary_id == b.id)), reveal=True)


@router.delete("/{bid}", status_code=204)
def remove(bid: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    b = beneficiary_service.get_owned(db, user, bid)
    beneficiary_service.remove(db, b)
    audit_service.log(db, "beneficiary.removed", user.id, "beneficiary", b.id)
    db.commit()
