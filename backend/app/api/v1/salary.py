from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.db.session import get_db
from app.domain.money import naira_to_kobo
from app.models import User
from app.providers.base import ProviderError, ProviderUnavailable
from app.schemas.salary import IncomeIn
from app.schemas.user import salary_account_out
from app.core.exceptions import AppError
from app.services import ledger_service as L
from app.services import salary_service, split_service

router = APIRouter(prefix="/salary", tags=["salary"])


@router.get("")
def get_salary(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    acct = salary_service.get_account(db, user.id)
    nxt = salary_service.next_expected_date(user.payday)
    return {"account": salary_account_out(acct) if acct else None, "balance": L.balance(db, L.salary_code(user.id)),
            "employer": user.employer, "expected_salary": user.expected_salary, "payday": user.payday,
            "next_expected_date": nxt, "expected_note": "Estimate only. Splits start when salary is actually received.",
            "unsplit_count": len(split_service.eligible_salary(db, user.id))}


@router.put("/income")
def set_income(body: IncomeIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    """A field that is left out stays as it was. A field sent as null (or empty) is cleared."""
    sent = body.model_fields_set
    if "employer" in sent:
        user.employer = (body.employer or "").strip() or None
    if "monthly_salary" in sent:
        user.expected_salary = naira_to_kobo(body.monthly_salary) if body.monthly_salary else None
    if "payday" in sent:
        user.payday = body.payday
    db.commit()
    return {"employer": user.employer, "expected_salary": user.expected_salary, "payday": user.payday,
            "next_expected_date": salary_service.next_expected_date(user.payday)}

@router.post("/account")
def ensure_account(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    """Provision (or retry provisioning) the dedicated salary account. Requires approved KYC."""
    if user.kyc_status != "approved":
        raise AppError(403, "Complete identity verification to get your salary account.", "kyc_required")
    try:
        acct = salary_service.provision(db, user)
    except ProviderUnavailable:
        raise AppError(503, "The payment provider is temporarily unavailable. Try again shortly.", "provider_unavailable")
    except ProviderError as exc:
        raise AppError(502, str(exc), "provider_error")
    db.commit()
    return salary_account_out(acct)
