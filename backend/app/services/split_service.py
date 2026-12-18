"""Orchestrates a salary split: engine decides, ledger records, transfers go out via jobs."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import conflict, unprocessable
from app.domain import statuses as S
from app.domain.split_engine import RuleSpec, compute_split
from app.models import Beneficiary, Rule, SplitAllocation, SplitRun, Transaction, User, Wallet
from app.services import kyc_service
from app.services import ledger_service as L
from app.services import notification_service
from app.workers import queue


def eligible_salary(db: Session, user_id: int) -> list[Transaction]:
    """Confirmed salary payments that have not been split yet (a payment is never split twice)."""
    split_ids = select(SplitRun.salary_transaction_id).where(SplitRun.user_id == user_id)
    return list(db.scalars(select(Transaction).where(
        Transaction.user_id == user_id, Transaction.type == S.TX_SALARY_IN, Transaction.status == S.TX_SUCCESS,
        Transaction.id.not_in(split_ids)).order_by(Transaction.id)))


def active_rules(db: Session, user_id: int) -> list[Rule]:
    """Active rules whose destination still exists. A rule pointing at a removed beneficiary or an archived wallet is ignored."""
    rules = db.scalars(select(Rule).where(Rule.user_id == user_id, Rule.status == S.RULE_ACTIVE).order_by(Rule.id))
    keep = []
    for r in rules:
        if r.dest_type == "wallet":
            w = db.get(Wallet, r.wallet_id)
            ok = bool(w and not w.archived)
        else:
            b = db.get(Beneficiary, r.beneficiary_id)
            ok = bool(b and not b.removed)
        if ok:
            keep.append(r)
    return keep


def _specs(rules: list[Rule]) -> list[RuleSpec]:
    return [RuleSpec(r.id, r.priority, i, r.method, r.value) for i, r in enumerate(rules)]  # i = creation order (rules sorted by id)


def _dest(db: Session, rule: Rule) -> tuple[str, str]:
    if rule.dest_type == "wallet":
        w = db.get(Wallet, rule.wallet_id)
        return w.name, w.category
    b = db.get(Beneficiary, rule.beneficiary_id)
    return b.name, b.category


def preview(db: Session, user: User) -> list[dict]:
    rules = active_rules(db, user.id)
    by_id = {r.id: r for r in rules}
    out = []
    for txn in eligible_salary(db, user.id):
        outcomes, remaining = compute_split(txn.amount_kobo, min(txn.amount_kobo, L.balance(db, L.salary_code(user.id))), _specs(rules)) if rules else ([], txn.amount_kobo)
        out.append({"salary_transaction_id": txn.id, "reference": txn.reference, "salary_amount": txn.amount_kobo, "remaining": remaining,
                    "allocations": [{"rule_name": by_id[o.rule_id].name, "destination": _dest(db, by_id[o.rule_id])[0],
                                     "priority": by_id[o.rule_id].priority, "requested": o.requested, "allocated": o.allocated,
                                     "status": "will_run" if o.executed else "will_skip"} for o in outcomes]})
    return out


def run_for_salary(db: Session, user: User, txn: Transaction, trigger: str, triggered_by: int | None = None) -> SplitRun | None:
    kyc_service.require_approved(user)
    txn = db.scalar(select(Transaction).where(Transaction.id == txn.id).with_for_update())
    existing = db.scalar(select(SplitRun).where(SplitRun.salary_transaction_id == txn.id))
    if existing:
        return existing  # same salary payment can never trigger a second split
    rules = active_rules(db, user.id)
    if not rules:
        raise unprocessable("You have no active split rules.", "no_active_rules")
    L.get_account(db, L.salary_code(user.id), lock=True)
    available = min(txn.amount_kobo, L.balance(db, L.salary_code(user.id)))
    outcomes, remaining = compute_split(txn.amount_kobo, available, _specs(rules))
    by_id = {r.id: r for r in rules}

    run = SplitRun(reference=L.new_reference("SR"), user_id=user.id, salary_transaction_id=txn.id, trigger=trigger,
                   triggered_by=triggered_by, salary_amount=txn.amount_kobo, remaining_amount=remaining)
    try:
        with db.begin_nested():
            db.add(run)
            db.flush()
    except IntegrityError:
        return db.scalar(select(SplitRun).where(SplitRun.salary_transaction_id == txn.id))

    for seq, o in enumerate(outcomes):
        rule = by_id[o.rule_id]
        label, category = _dest(db, rule)
        al = SplitAllocation(run_id=run.id, sequence=seq, rule_id=rule.id, rule_name=rule.name, dest_type=rule.dest_type,
                             dest_id=rule.wallet_id or rule.beneficiary_id, dest_label=label, priority=rule.priority,
                             requested_amount=o.requested, allocated_amount=o.allocated, available_before=o.available_before)
        db.add(al)
        db.flush()
        if not o.executed:
            al.status = S.AL_SKIPPED
            al.reason = S.SKIP_INSUFFICIENT if o.requested > 0 else "Skipped - amount rounds to zero"
            continue
        if rule.dest_type == "wallet":
            t = Transaction(reference=L.new_reference("WAL"), user_id=user.id, type=S.TX_WALLET_ALLOC, status=S.TX_SUCCESS, amount_kobo=o.allocated,
                            description=f"Allocated to {label}", category=category, wallet_id=rule.wallet_id, split_run_id=run.id,
                            allocation_id=al.id, idempotency_key=f"alloc:{run.id}:{rule.id}")
            db.add(t)
            db.flush()
            L.post(db, t, [(L.salary_code(user.id), "debit", o.allocated), (L.wallet_code(user.id, rule.wallet_id), "credit", o.allocated)])
            al.status, al.transaction_id = S.AL_SUCCESS, t.id
        else:
            t = Transaction(reference=L.new_reference("TRF"), user_id=user.id, type=S.TX_BENEFICIARY, status=S.TX_PENDING, amount_kobo=o.allocated,
                            description=f"Transfer to {label}", category=category, beneficiary_id=rule.beneficiary_id, split_run_id=run.id,
                            allocation_id=al.id, idempotency_key=f"alloc:{run.id}:{rule.id}")
            db.add(t)
            db.flush()
            t.provider_reference = f"paysplit-tr-{t.id:08d}"  # same reference on every retry of this payout
            L.post(db, t, [(L.salary_code(user.id), "debit", o.allocated), (L.CLEARING, "credit", o.allocated)])  # funds committed
            al.status, al.transaction_id = S.AL_PENDING, t.id
            queue.enqueue(db, "execute_transfer", {"transaction_id": t.id}, unique_key=f"transfer:{t.id}")
    db.flush()
    refresh_run(db, run, user)
    return run


def refresh_run(db: Session, run: SplitRun, user: User | None = None) -> None:
    db.refresh(run, ["allocations"])
    statuses = [a.status for a in run.allocations]
    if S.AL_PENDING in statuses:
        new = S.RUN_PENDING
    elif statuses and all(s == S.AL_SUCCESS for s in statuses):
        new = S.RUN_SUCCESS
    elif S.AL_SUCCESS not in statuses:
        new = S.RUN_FAILED
    else:
        new = S.RUN_PARTIAL
    old, run.status = run.status, new
    if new != old and new != S.RUN_PENDING:
        user = user or db.get(User, run.user_id)
        titles = {S.RUN_SUCCESS: "Salary split completed", S.RUN_PARTIAL: "Salary split partially completed", S.RUN_FAILED: "Salary split failed"}
        done = sum(a.allocated_amount for a in run.allocations if a.status == S.AL_SUCCESS)
        notification_service.notify(db, user, "split_" + new, titles[new],
                                    f"NGN {done / 100:,.2f} of your NGN {run.salary_amount / 100:,.2f} salary was allocated. "
                                    f"NGN {run.remaining_amount / 100:,.2f} remains in your salary account.",
                                    dedupe_key=f"split_result:{run.id}:{new}")


def auto_split(db: Session, txn_id: int) -> None:
    txn = db.get(Transaction, txn_id)
    user = db.get(User, txn.user_id)
    if user.kyc_status != S.KYC_APPROVED:
        return
    if not active_rules(db, user.id):
        notification_service.notify(
            db,
            user,
            "no_rules",
            "Salary received, no active rules",
            "Your salary is waiting in your salary account. Create and activate a split rule, then tap Run Now.",
            dedupe_key=f"no_rules:{txn.id}",
        )
        return
    run_for_salary(db, user, txn, "auto")


def run_now(db: Session, user: User, actor_id: int | None = None) -> list[SplitRun]:
    kyc_service.require_approved(user)
    pending = eligible_salary(db, user.id)
    if not pending:
        raise conflict("There is no unsplit salary to distribute.", "nothing_to_split")
    return [r for t in pending if (r := run_for_salary(db, user, t, "manual", actor_id))]
