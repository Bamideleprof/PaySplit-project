from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import bad_request, conflict, unprocessable
from app.domain import statuses as S
from app.models import Rule, User
from app.services import beneficiary_service, kyc_service, wallet_service


def validate_percent_total(db: Session, user: User, new_bp: int, exclude_id: int | None) -> None:
    others = db.scalars(select(Rule).where(Rule.user_id == user.id, Rule.method == "percent", Rule.status == S.RULE_ACTIVE)).all()
    if sum(r.value for r in others if r.id != exclude_id) + new_bp > 10_000:
        raise unprocessable("Your active percentage rules would add up to more than 100% of your salary.", "percent_over_100")


def _check(db: Session, user: User, d: dict, existing: Rule | None) -> None:
    if d["dest_type"] not in ("wallet", "beneficiary"):
        raise bad_request("Choose Wallet or Beneficiary as the destination.")
    if d["method"] not in ("fixed", "percent"):
        raise bad_request("Choose a fixed amount or a percentage.")
    if not 1 <= d["priority"] <= 10:
        raise bad_request("Priority must be between 1 (highest) and 10 (lowest).")
    if d["value"] <= 0 or (d["method"] == "percent" and d["value"] > 10_000):
        raise unprocessable("Enter a valid amount or a percentage between 0 and 100.")
    if d["dest_type"] == "wallet":
        wallet_service.get_owned(db, user, d["wallet_id"])
        clash = db.scalar(select(Rule).where(Rule.wallet_id == d["wallet_id"]))
    else:
        beneficiary_service.get_owned(db, user, d["beneficiary_id"])
        clash = db.scalar(select(Rule).where(Rule.beneficiary_id == d["beneficiary_id"]))
    if clash and (not existing or clash.id != existing.id):
        raise conflict("This destination already has a split rule. Reconfigure it instead.", "rule_exists")
    if d["status"] == S.RULE_ACTIVE:
        kyc_service.require_approved(user)
        if d["method"] == "percent":
            validate_percent_total(db, user, d["value"], existing.id if existing else None)


def create(db: Session, user: User, d: dict) -> Rule:
    d = {"wallet_id": None, "beneficiary_id": None, **d}
    _check(db, user, d, None)
    rule = Rule(user_id=user.id, **d)
    db.add(rule)
    db.flush()
    return rule


def update(db: Session, user: User, rule: Rule, d: dict) -> Rule:
    d = {"wallet_id": None, "beneficiary_id": None, **d}
    _check(db, user, d, rule)
    for k, v in d.items():
        setattr(rule, k, v)
    db.flush()
    return rule


def set_status(db: Session, user: User, rule: Rule, status: str) -> Rule:
    if status not in (S.RULE_ACTIVE, S.RULE_PAUSED, S.RULE_DRAFT):
        raise bad_request("Invalid status.")
    if status == S.RULE_ACTIVE:
        kyc_service.require_approved(user)
        if rule.method == "percent":
            validate_percent_total(db, user, rule.value, rule.id)
    rule.status = status
    return rule
