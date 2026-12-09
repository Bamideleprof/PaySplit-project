from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.core.exceptions import not_found
from app.db.session import get_db
from app.models import SplitRun, User
from app.schemas.split import run_out
from app.services import audit_service, kyc_service, split_service
from app.workers import queue

router = APIRouter(prefix="/splits", tags=["splits"])


@router.get("")
def history(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    runs = db.scalars(select(SplitRun).where(SplitRun.user_id == user.id).order_by(SplitRun.id.desc()).limit(100)).all()
    return [run_out(r) for r in runs]


@router.get("/run-now/preview")
def preview(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    kyc_service.require_approved(user)
    return split_service.preview(db, user)


@router.post("/run-now")
def run_now(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    runs = split_service.run_now(db, user, user.id)
    audit_service.log(db, "split.run_now", user.id, "user", user.id, {"runs": [r.reference for r in runs]})
    db.commit()
    return [run_out(r, detail=True) for r in runs]


@router.get("/{run_id}")
def detail(run_id: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    r = db.get(SplitRun, run_id)
    if not r or r.user_id != user.id:
        raise not_found("Split run not found.")
    return run_out(r, detail=True)
