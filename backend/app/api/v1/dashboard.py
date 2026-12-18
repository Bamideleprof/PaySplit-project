from collections import OrderedDict
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_customer
from app.api.v1.transactions import names
from app.db.session import get_db
from app.domain.split_engine import RuleSpec, requested_amount
from app.models import Beneficiary, Rule, SplitRun, Transaction, User, Wallet
from app.schemas.split import run_out
from app.schemas.transaction import txn_out
from app.schemas.user import salary_account_out
from app.schemas.wallet import wallet_out
from app.services import ledger_service as L
from app.services import salary_service, split_service, wallet_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(user: User = Depends(get_customer), db: Session = Depends(get_db)):
    acct = salary_service.get_account(db, user.id)
    wallets = db.scalars(select(Wallet).where(Wallet.user_id == user.id, Wallet.archived.is_(False)).order_by(Wallet.id)).all()
    wouts = [wallet_out(w, wallet_service.stats(db, w)) for w in wallets]
    rules = split_service.active_rules(db, user.id)
    last_salary = db.scalar(select(Transaction).where(Transaction.user_id == user.id, Transaction.type == "salary_in").order_by(Transaction.id.desc()))
    base = (last_salary.amount_kobo if last_salary else user.expected_salary) or 0
    configured = sum(requested_amount(base, RuleSpec(r.id, r.priority, 0, r.method, r.value)) for r in rules) if base else 0
    runs = db.scalars(select(SplitRun).where(SplitRun.user_id == user.id).order_by(SplitRun.id.desc()).limit(1)).all()
    months: "OrderedDict[str, dict]" = OrderedDict()
    today = date.today()
    for i in range(8, -1, -1):
        y, m = today.year, today.month - i
        while m <= 0:
            y, m = y - 1, m + 12
        months[f"{y}-{m:02d}"] = {"month": date(y, m, 1).strftime("%b"), "wallets": 0, "beneficiaries": 0}
    for t in db.scalars(select(Transaction).where(Transaction.user_id == user.id, Transaction.status == "successful",
                                                  Transaction.type.in_(["wallet_allocation", "beneficiary_transfer"]))):
        k = t.created_at.strftime("%Y-%m")
        if k in months:
            months[k]["wallets" if t.type == "wallet_allocation" else "beneficiaries"] += t.amount_kobo
    recent = db.scalars(select(Transaction).where(Transaction.user_id == user.id).order_by(Transaction.id.desc()).limit(5)).all()
    w, b = names(db, recent)
    nxt = salary_service.next_expected_date(user.payday)
    has_salary_this_month = bool(last_salary and last_salary.created_at.strftime("%Y-%m") == today.strftime("%Y-%m"))
    steps = {"signup": True, "kyc": user.kyc_status == "approved",
             "setup": bool(user.payday and wallets and rules)}
    return {
        "user": {"first_name": user.first_name, "kyc_status": user.kyc_status, "country": user.country},
        "salary_account": salary_account_out(acct) if acct else None,
        "salary_balance": L.balance(db, L.salary_code(user.id)),
        "split_allocation": {"amount": configured, "pct_of_salary": round(configured * 100 / base) if base else 0, "rules": len(rules)},
        "total_in_wallets": sum(x["balance"] for x in wouts), "wallet_count": len(wouts),
        "target_wallets": sum(1 for x in wouts if x["target_amount"]),
        "next_expected_date": nxt, "fund_status": "received" if has_salary_this_month else "awaited",
        "unsplit_count": len(split_service.eligible_salary(db, user.id)),
        "latest_run": run_out(runs[0]) if runs else None,
        "cashflow": list(months.values()), "wallets": wouts[:5],
        "recent": [txn_out(t, w.get(t.wallet_id), b.get(t.beneficiary_id)) for t in recent],
        "onboarding": {"steps": steps, "percent": round(100 * sum(steps.values()) / 3)},
    }
