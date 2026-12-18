from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_admin
from app.api.v1.transactions import names
from app.core.exceptions import bad_request, conflict, not_found
from app.core.rate_limiter import rate_limit
from app.db.session import get_db
from app.domain.money import naira_to_kobo
from app.models import AdminPayin, AuditLog, Beneficiary, KycRecord, Rule, SalaryAccount, SplitRun, Transaction, User, Wallet
from app.schemas.admin import AdminProfileIn
from app.schemas.beneficiary import beneficiary_out
from app.schemas.rule import rule_out
from app.schemas.split import run_out
from app.schemas.transaction import txn_out
from app.schemas.user import salary_account_out, user_out
from app.schemas.wallet import wallet_out
from app.services import audit_service, kyc_service, salary_service, split_service, wallet_service
from app.services import ledger_service as L

router = APIRouter(prefix="/admin", tags=["admin"])


def _eligibility(db: Session, u: User) -> tuple[bool, str | None]:
    acct = db.scalar(select(SalaryAccount).where(SalaryAccount.user_id == u.id))
    if u.kyc_status != "approved":
        return False, "Not verified (KYC not approved)"
    if not acct or acct.status != "active":
        return False, "Salary account not provisioned yet"
    return True, None


def _total_paid(db, uid=None) -> int:
    q = select(func.coalesce(func.sum(Transaction.amount_kobo), 0)).where(Transaction.type == "salary_in", Transaction.status == "successful")
    if uid:
        q = q.where(Transaction.user_id == uid)
    return int(db.scalar(q) or 0)


def _user_row(db: Session, u: User) -> dict:
    acct = db.scalar(select(SalaryAccount).where(SalaryAccount.user_id == u.id))
    ok, why = _eligibility(db, u)
    return {"id": u.id, "name": u.full_name, "email": u.email, "country": u.country, "joined": u.created_at, "kyc_status": u.kyc_status,
            "salary_account": salary_account_out(acct) if acct else None, "total_paid": _total_paid(db, u.id), "payday": u.payday,
            "expected_salary": u.expected_salary, "payin_eligible": ok, "payin_blocked_reason": why}


def _salary_row(db: Session, t: Transaction) -> dict:
    u = db.get(User, t.user_id)
    return {"id": t.id, "reference": t.reference, "provider_reference": t.provider_reference, "employee": u.full_name, "email": u.email,
            "amount": t.amount_kobo, "status": t.status, "created_at": t.created_at}


@router.get("/overview")
def overview(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    users = db.scalars(select(User).where(User.role == "user")).all()
    verified = sum(1 for u in users if u.kyc_status == "approved")
    pending = sum(1 for u in users if u.kyc_status == "pending_review")
    recent_users = sorted(users, key=lambda u: u.id, reverse=True)[:7]
    recent_pay = db.scalars(select(Transaction).where(Transaction.type == "salary_in").order_by(Transaction.id.desc()).limit(7)).all()
    return {"total_users": len(users), "verified_users": verified, "unverified_users": len(users) - verified, "pending_verification": pending,
            "verification_rate": round(100 * verified / len(users)) if users else 0, "total_salary_paid": _total_paid(db),
            "paid_employees": db.scalar(
                select(func.count(func.distinct(Transaction.user_id))).where(
                    Transaction.type == "salary_in",
                    Transaction.status == "successful",
                )
            ) or 0,
            "recent_users": [_user_row(db, u) for u in recent_users], "recent_salary": [_salary_row(db, t) for t in recent_pay]}


@router.get("/users")
def users(q: str | None = None, kyc: str | None = Query(None, pattern="^(verified|unverified)$"),
          admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    stmt = select(User).where(User.role == "user")
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(User.email.ilike(like), User.first_name.ilike(like), User.last_name.ilike(like)))
    if kyc == "verified":
        stmt = stmt.where(User.kyc_status == "approved")
    elif kyc == "unverified":
        stmt = stmt.where(User.kyc_status != "approved")
    rows = db.scalars(stmt.order_by(User.id.desc()).limit(200)).all()
    return {"items": [_user_row(db, u) for u in rows]}


def _customer(db, uid) -> User:
    u = db.get(User, uid)
    if not u or u.role != "user":
        raise not_found("User not found.")
    return u


@router.get("/users/{uid}")
def user_detail(uid: int, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    u = _customer(db, uid)
    audit_service.log(db, "admin.view_user", admin.id, "user", uid, ip=client_ip(request))
    db.commit()
    wallets = db.scalars(select(Wallet).where(Wallet.user_id == uid, Wallet.archived.is_(False))).all()
    benes = db.scalars(select(Beneficiary).where(Beneficiary.user_id == uid, Beneficiary.removed.is_(False))).all()
    rules = db.scalars(select(Rule).where(Rule.user_id == uid).order_by(Rule.priority, Rule.id)).all()
    txns = db.scalars(
        select(Transaction)
        .where(Transaction.user_id == uid, Transaction.type != "settlement")
        .order_by(Transaction.id.desc())
        .limit(50)
    ).all()
    internal_txns = db.scalars(
        select(Transaction)
        .where(Transaction.user_id == uid, Transaction.type == "settlement")
        .order_by(Transaction.id.desc())
        .limit(50)
    ).all()
    runs = db.scalars(select(SplitRun).where(SplitRun.user_id == uid).order_by(SplitRun.id.desc()).limit(50)).all()
    kyc = db.scalar(select(KycRecord).where(KycRecord.user_id == uid))
    w, b = names(db, [*txns, *internal_txns])

    def label(r):
        if r.dest_type == "wallet":
            return f"{db.get(Wallet, r.wallet_id).name} (wallet)"
        bb = db.get(Beneficiary, r.beneficiary_id)
        return f"{bb.name} ({bb.bank_name})"

    return {
        "user": {**_user_row(db, u), "phone_masked": ("*" * 8 + u.phone[-4:]) if u.phone else None},
        "counts": {"wallets": len(wallets), "beneficiaries": len(benes), "active_rules": sum(1 for r in rules if r.status == "active"),
                   "wallet_balance": sum(wallet_service.balance(db, x) for x in wallets)},
        "transactions": [txn_out(t, w.get(t.wallet_id), b.get(t.beneficiary_id)) for t in txns],
        "internal_transactions": [txn_out(t, w.get(t.wallet_id), b.get(t.beneficiary_id)) for t in internal_txns],
        "rules": [rule_out(r, label(r)) for r in rules],
        "wallets": [wallet_out(x, wallet_service.stats(db, x)) for x in wallets],
        "beneficiaries": [beneficiary_out(x) for x in benes],  # always masked for admins
        "runs": [run_out(r, detail=True) for r in runs],
        "kyc": [{"check": "Identity (" + (kyc.id_type or "-").upper() + ")", "status": kyc.identity_status, "id_masked": f"*******{kyc.id_last4}" if kyc and kyc.id_last4 else None},
                {"check": "Biometric selfie", "status": kyc.liveness_status}] if kyc else [],
    }


@router.get("/users/{uid}/payin")
def payin_info(uid: int, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    u = _customer(db, uid)
    ok, why = _eligibility(db, u)
    acct = db.scalar(select(SalaryAccount).where(SalaryAccount.user_id == uid))
    rules = sorted(split_service.active_rules(db, uid), key=lambda r: (r.priority, r.id))
    return {"eligible": ok, "reason": why, "user": {"id": u.id, "name": u.full_name},
            "account": salary_account_out(acct) if acct and ok else None,
            "rules": [{"name": r.name, "dest_type": r.dest_type, "method": r.method, "value": r.value, "priority": r.priority} for r in rules],
            "instructions": "Transfer the exact amount to this dedicated salary account. PaySplit records the pay-in only after receiving and verifying Paystack's successful payment webhook."}


@router.post(
    "/users/{uid}/payin",
    dependencies=[Depends(rate_limit("admin_payin_create", 10, 60))],
)
def start_payin(
    uid: int,
    body: dict,
    request: Request,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Create a tracked admin pay-in request; provider confirmation is separate."""
    u = _customer(db, uid)
    ok, why = _eligibility(db, u)
    if not ok:
        raise conflict(why or "User is not eligible.", "not_eligible")

    try:
        amount = naira_to_kobo(body.get("amount"))
    except (ValueError, TypeError):
        raise bad_request("Enter a valid amount.")

    if amount <= 0:
        raise bad_request("Enter an amount greater than zero.")

    with salary_service.salary_user_lock(db, u.id):
        payin = AdminPayin(
            admin_id=admin.id,
            user_id=u.id,
            amount_kobo=amount,
            status="pending",
        )
        db.add(payin)
        db.flush()

        audit_service.log(
            db,
            "admin.payin_initiated",
            admin.id,
            "admin_payin",
            payin.id,
            {"user_id": u.id, "amount_kobo": amount},
            ip=client_ip(request),
        )

        db.commit()
        db.refresh(payin)

    return {
        "payin_id": payin.id,
        "status": payin.status,
        "amount_kobo": payin.amount_kobo,
        "message": (
            "Transfer the exact amount to the user's dedicated salary account. "
            "This request updates only after Paystack confirms the payment."
        ),
    }


@router.get("/payins/{payin_id}")
def get_payin_status(
    payin_id: int,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    payin = db.get(AdminPayin, payin_id)
    if not payin:
        raise not_found("Pay-in request not found.")

    split_run = (
        db.scalar(
            select(SplitRun).where(
                SplitRun.salary_transaction_id == payin.transaction_id
            )
        )
        if payin.transaction_id
        else None
    )

    return {
        "payin_id": payin.id,
        "status": payin.status,
        "amount_kobo": payin.amount_kobo,
        "candidate_provider_reference": payin.candidate_provider_reference,
        "provider_reference": payin.provider_reference,
        "transaction_id": payin.transaction_id,
        "confirmed_by": payin.confirmed_by,
        "created_at": payin.created_at,
        "confirmed_at": payin.confirmed_at,
        "split_status": split_run.status if split_run else None,
    }

@router.post("/payins/{payin_id}/reconcile")
def reconcile_admin_payin(
    payin_id: int,
    body: dict,
    request: Request,
    admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Link a candidate salary credit after explicit admin verification."""
    payin = db.scalar(
        select(AdminPayin)
        .where(AdminPayin.id == payin_id)
        .with_for_update()
    )
    if not payin:
        raise not_found("Pay-in request not found.")

    if payin.status not in ("review_required", "ambiguous"):
        raise conflict(
            "This pay-in has no unresolved salary-credit candidate.",
            "payin_not_reconcilable",
        )

    raw_id = body.get("transaction_id")
    if isinstance(raw_id, bool):
        raise bad_request("Enter a valid salary transaction ID.")

    try:
        transaction_id = int(raw_id)
    except (TypeError, ValueError):
        raise bad_request("Enter a valid salary transaction ID.")

    if transaction_id <= 0:
        raise bad_request("Enter a valid salary transaction ID.")

    txn = db.get(Transaction, transaction_id)
    if not txn:
        raise not_found("Salary transaction not found.")

    if (
        txn.user_id != payin.user_id
        or txn.type != "salary_in"
        or txn.status != "successful"
        or txn.amount_kobo != payin.amount_kobo
        or not payin.candidate_provider_reference
        or txn.provider_reference != payin.candidate_provider_reference
    ):
        raise conflict(
            "The selected transaction does not match this pay-in candidate.",
            "payin_transaction_mismatch",
        )

    already_linked = db.scalar(
        select(AdminPayin.id).where(
            AdminPayin.transaction_id == txn.id,
            AdminPayin.id != payin.id,
        )
    )
    if already_linked:
        raise conflict(
            "This salary transaction is already linked to another pay-in.",
            "payin_transaction_already_linked",
        )

    payin.status = "confirmed"
    payin.transaction_id = txn.id
    payin.provider_reference = txn.provider_reference
    payin.confirmed_by = admin.id
    payin.confirmed_at = func.now()

    audit_service.log(
        db,
        "admin.payin_reconciled",
        admin.id,
        "admin_payin",
        payin.id,
        {
            "user_id": payin.user_id,
            "amount_kobo": payin.amount_kobo,
            "transaction_id": txn.id,
            "provider_reference": txn.provider_reference,
        },
        ip=client_ip(request),
    )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint_name = getattr(
            getattr(exc.orig, "diag", None), "constraint_name", None
        )
        sqlite_duplicate = (
            db.get_bind().dialect.name == "sqlite"
            and "UNIQUE constraint failed: admin_payins.transaction_id"
            in str(exc.orig)
        )
        if (
            constraint_name == "uq_admin_payins_transaction_id"
            or sqlite_duplicate
        ):
            raise conflict(
                "This salary transaction is already linked to another pay-in.",
                "payin_transaction_already_linked",
            ) from exc
        raise

    db.refresh(payin)

    return {
        "payin_id": payin.id,
        "status": payin.status,
        "transaction_id": payin.transaction_id,
        "provider_reference": payin.provider_reference,
        "confirmed_by": payin.confirmed_by,
        "confirmed_at": payin.confirmed_at,
    }


@router.get("/salary-transactions")
def salary_transactions(q: str | None = None, status: str | None = None, page: int = Query(1, ge=1),
                        admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    stmt = select(Transaction).where(Transaction.type == "salary_in")
    if status:
        stmt = stmt.where(Transaction.status == status)
    if q:
        like = f"%{q.strip()}%"
        ids = select(User.id).where(or_(User.email.ilike(like), User.first_name.ilike(like), User.last_name.ilike(like)))
        stmt = stmt.where(or_(Transaction.user_id.in_(ids), Transaction.reference.ilike(like), Transaction.provider_reference.ilike(like)))
    rows = db.scalars(stmt.order_by(Transaction.id.desc()).offset((page - 1) * 20).limit(20)).all()
    return {"items": [_salary_row(db, t) for t in rows]}


@router.get("/runs")
def runs(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(SplitRun).order_by(SplitRun.id.desc()).limit(50)).all()
    return {"items": [{**run_out(r, detail=True), "user": db.get(User, r.user_id).full_name} for r in rows]}


@router.get("/audit")
def audit(admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(100)).all()
    return {"items": [{"id": a.id, "actor_id": a.actor_id, "action": a.action, "target": f"{a.target_type}:{a.target_id}", "meta": a.meta, "created_at": a.created_at} for a in rows]}


@router.get("/me")
def admin_me(admin: User = Depends(get_current_admin)):
    return user_out(admin)


@router.patch("/me")
def admin_update(body: AdminProfileIn, request: Request, admin: User = Depends(get_current_admin), db: Session = Depends(get_db)):
    if body.first_name:
        admin.first_name = body.first_name.strip()
    if body.last_name:
        admin.last_name = body.last_name.strip()
    if body.phone:
        admin.phone = kyc_service.normalize_phone("Nigeria", body.phone)
    audit_service.log(db, "admin.profile_updated", admin.id, "user", admin.id, ip=client_ip(request))
    db.commit()
    return user_out(admin)
