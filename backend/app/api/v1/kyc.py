from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.core.rate_limiter import rate_limit
from app.db.session import get_db
from app.models import User
from app.schemas.kyc import IdentityIn, LivenessIn, ProfileBasicsIn
from app.services import kyc_service

router = APIRouter(prefix="/kyc", tags=["kyc"])


def _status(db: Session, user: User) -> dict:
    rec = kyc_service.get_record(db, user)
    return {"status": user.kyc_status, "country": user.country, "phone": user.phone, "id_type": rec.id_type,
            "id_masked": f"*******{rec.id_last4}" if rec.id_last4 else None,
            "identity_status": rec.identity_status, "liveness_status": rec.liveness_status}


@router.get("")
def status(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    out = _status(db, user)
    db.commit()
    return out


@router.post("/profile")
def profile(body: ProfileBasicsIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    kyc_service.set_profile(db, user, body.country, body.phone)
    db.commit()
    return _status(db, user)


@router.post("/identity", dependencies=[Depends(rate_limit("kyc_id", 10, 600))])
def identity(body: IdentityIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    kyc_service.submit_identity(db, user, body.id_type, body.id_number)
    db.commit()
    return _status(db, user)


@router.post("/liveness", dependencies=[Depends(rate_limit("kyc_live", 10, 600))])
def liveness(body: LivenessIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    kyc_service.submit_liveness(db, user, body.id_number, body.selfie_image)
    db.commit()
    return _status(db, user)


@router.post("/session", dependencies=[Depends(rate_limit("kyc_session", 6, 600))])
def hosted_session(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    """International users: returns the hosted verification URL to redirect the user to."""
    url = kyc_service.start_hosted_session(db, user)
    db.commit()
    return {"url": url, **_status(db, user)}
