from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.core.exceptions import not_found, unprocessable
from app.db.session import get_db
from app.models import Beneficiary, Rule, SplitAllocation, SplitRun, User, Wallet
from app.schemas.rule import RuleIn, RuleStatusIn, rule_out
from app.services import audit_service, rule_service

router = APIRouter(prefix="/rules", tags=["rules"])


def _label(db, r: Rule) -> str:
    if r.dest_type == "wallet":
        w = db.get(Wallet, r.wallet_id)
        return f"{w.name} (wallet)" + (" - REMOVED" if w.archived else "")
    b = db.get(Beneficiary, r.beneficiary_id)
    return f"{b.name} ({b.bank_name})" + (" - REMOVED" if b.removed else "")


def _month_alloc(db, r: Rule) -> int:
    start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return int(db.scalar(select(func.coalesce(func.sum(SplitAllocation.allocated_amount), 0)).join(SplitRun, SplitRun.id == SplitAllocation.run_id)
                         .where(SplitAllocation.rule_id == r.id, SplitAllocation.status == "successful", SplitRun.created_at >= start)) or 0)


def _owned(db, user, rid) -> Rule:
    r = db.get(Rule, rid)
    if not r or r.user_id != user.id:
        raise not_found("Rule not found.")
    return r


def _data(body: RuleIn) -> dict:
    try:
        return body.to_service()
    except ValueError as exc:
        raise unprocessable(str(exc))


@router.get("")
def list_rules(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    rs = db.scalars(select(Rule).where(Rule.user_id == user.id).order_by(Rule.priority, Rule.id)).all()
    return [rule_out(r, _label(db, r), _month_alloc(db, r)) for r in rs]


@router.post("", status_code=201)
def create(body: RuleIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    r = rule_service.create(db, user, _data(body))
    audit_service.log(db, "rule.created", user.id, "rule", r.id, {"status": r.status})
    db.commit()
    return rule_out(r, _label(db, r))


@router.put("/{rid}")
def update(rid: int, body: RuleIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    r = rule_service.update(db, user, _owned(db, user, rid), _data(body))
    audit_service.log(db, "rule.updated", user.id, "rule", r.id)
    db.commit()
    return rule_out(r, _label(db, r))


@router.patch("/{rid}/status")
def status(rid: int, body: RuleStatusIn, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    r = rule_service.set_status(db, user, _owned(db, user, rid), body.status)
    audit_service.log(db, "rule.status", user.id, "rule", r.id, {"status": body.status})
    db.commit()
    return rule_out(r, _label(db, r))


@router.delete("/{rid}", status_code=204)
def delete(rid: int, user: User = Depends(get_customer), db: Session = Depends(get_db)):
    r = _owned(db, user, rid)
    audit_service.log(db, "rule.deleted", user.id, "rule", r.id)
    db.delete(r)  # past executions keep their own snapshots
    db.commit()
