from sqlalchemy import func, select

from app.models import LedgerEntry, Transaction
from tests.helpers import onboard, pay_in

K = 100


def build_brief_setup(env, h):
    """The brief's example: 10% tithe wallet, 100k mother, 50k brother, 200k savings."""
    c = env.client
    tithe = c.post("/v1/wallets", headers=h, json={"name": "Tithe", "category": "Other"}).json()["id"]
    savings = c.post("/v1/wallets", headers=h, json={"name": "Savings", "category": "Savings", "target_amount": 2_500_000}).json()["id"]
    mother = c.post("/v1/beneficiaries", headers=h, json={"bank_code": "001", "bank_name": "Test Bank", "account_number": "0123456789", "category": "Family"}).json()["id"]
    brother = c.post("/v1/beneficiaries", headers=h, json={"bank_code": "001", "bank_name": "Test Bank", "account_number": "0123456780", "category": "Family"}).json()["id"]
    rules = [
        {"name": "Tithe", "dest_type": "wallet", "wallet_id": tithe, "method": "percent", "value": 10, "priority": 1},
        {"name": "Mother", "dest_type": "beneficiary", "beneficiary_id": mother, "method": "fixed", "value": 100_000, "priority": 2},
        {"name": "Brother", "dest_type": "beneficiary", "beneficiary_id": brother, "method": "fixed", "value": 50_000, "priority": 3},
        {"name": "Savings", "dest_type": "wallet", "wallet_id": savings, "method": "fixed", "value": 200_000, "priority": 4},
    ]
    for r in rules:
        assert c.post("/v1/rules", headers=h, json={**r, "status": "active"}).status_code == 201
    return tithe, savings


def ledger_balanced(db):
    d = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount_kobo), 0)).where(LedgerEntry.direction == "debit"))
    c = db.scalar(select(func.coalesce(func.sum(LedgerEntry.amount_kobo), 0)).where(LedgerEntry.direction == "credit"))
    return d == c


def test_full_salary_flow_600k(env, db):
    h = onboard(env)
    tithe, savings = build_brief_setup(env, h)
    assert pay_in(env, 600_000 * K).json()["status"] == "ok"
    runs = env.client.get("/v1/splits", headers=h).json()
    assert len(runs) == 1 and runs[0]["status"] == "successful"
    assert runs[0]["to_wallets"] == 260_000 * K and runs[0]["to_beneficiaries"] == 150_000 * K and runs[0]["remaining"] == 190_000 * K
    assert env.client.get(f"/v1/wallets/{tithe}", headers=h).json()["balance"] == 60_000 * K
    assert env.client.get("/v1/salary", headers=h).json()["balance"] == 190_000 * K  # remainder stays
    assert sorted(env.pay.sent.values()) == [50_000 * K, 100_000 * K]
    assert ledger_balanced(db)
    detail = env.client.get(f"/v1/splits/{runs[0]['id']}", headers=h).json()
    assert [a["status"] for a in detail["allocations"]] == ["successful"] * 4


def test_duplicate_webhook_and_duplicate_reference_never_split_twice(env, db):
    h = onboard(env)
    build_brief_setup(env, h)
    pay_in(env, 600_000 * K, reference="SAL-REF-1")
    again = pay_in(env, 600_000 * K, reference="SAL-REF-1")  # same event replayed
    assert again.json()["status"] == "duplicate"
    assert len(env.client.get("/v1/splits", headers=h).json()) == 1
    assert db.scalar(select(func.count()).select_from(Transaction).where(Transaction.type == "salary_in")) == 1
    assert len(env.pay.sent) == 2


def test_bad_signature_rejected(env):
    r = env.client.post("/v1/webhooks/paystack", content=b"{}", headers={"x-paystack-signature": "nope"})
    assert r.status_code == 401


def test_insufficient_funds_skips_rule_and_marks_partial(env):
    h = onboard(env)
    c = env.client
    a = c.post("/v1/wallets", headers=h, json={"name": "A", "category": "Savings"}).json()["id"]
    b = c.post("/v1/wallets", headers=h, json={"name": "B", "category": "Rent"}).json()["id"]
    for name, wid, val, prio in (("A", a, 80_000, 1), ("B", b, 50_000, 2)):
        c.post("/v1/rules", headers=h, json={"name": name, "dest_type": "wallet", "wallet_id": wid, "method": "fixed", "value": val, "priority": prio, "status": "active"})
    pay_in(env, 100_000 * K)
    run = c.get("/v1/splits", headers=h).json()[0]
    assert run["status"] == "partially_completed" and run["remaining"] == 20_000 * K
    detail = c.get(f"/v1/splits/{run['id']}", headers=h).json()
    skipped = [x for x in detail["allocations"] if x["status"] == "skipped"][0]
    assert skipped["requested"] == 50_000 * K and skipped["available_before"] == 20_000 * K and "insufficient" in skipped["reason"].lower()


def test_failed_transfer_returns_money_and_is_recorded(env, db):
    from app.providers.base import ProviderError
    h = onboard(env)
    build_brief_setup(env, h)
    env.pay.fail_with = ProviderError("Recipient bank unavailable")
    pay_in(env, 600_000 * K)
    run = env.client.get("/v1/splits", headers=h).json()[0]
    assert run["status"] == "partially_completed"
    assert run["to_beneficiaries"] == 50_000 * K  # one payout succeeded, one failed
    assert env.client.get("/v1/salary", headers=h).json()["balance"] == (190_000 + 100_000) * K  # failed amount released back
    assert ledger_balanced(db)
    failed = [t for t in env.client.get("/v1/transactions?status=failed", headers=h).json()["items"]]
    assert len(failed) == 1 and failed[0]["failure_reason"]


def test_network_error_retries_with_same_reference_and_never_double_pays(env, db):
    from app.providers.base import ProviderUnavailable
    from app.services import transfer_service
    h = onboard(env)
    build_brief_setup(env, h)
    env.pay.fail_with = ProviderUnavailable("timeout")
    pay_in(env, 600_000 * K)  # one transfer's job fails with an unknown outcome and is re-queued
    pending = db.scalars(select(Transaction).where(Transaction.status == "pending")).all()
    assert len(pending) == 1
    ref = pending[0].provider_reference
    transfer_service.execute(db, pending[0].id)  # retry: asks the provider first, then re-sends with the SAME reference
    db.commit()
    assert env.pay.sent.get(ref) == pending[0].amount_kobo
    assert sorted(env.pay.sent.values()) == [50_000 * K, 100_000 * K]
    assert db.get(Transaction, pending[0].id).status == "successful"
    transfer_service.execute(db, pending[0].id)  # replaying a finished transfer does nothing
    assert len(env.pay.sent) == 2


def test_run_now_after_salary_with_no_rules_and_no_double_split(env):
    h = onboard(env)
    c = env.client
    pay_in(env, 100_000 * K)
    assert c.get("/v1/splits", headers=h).json() == []
    assert c.get("/v1/dashboard", headers=h).json()["unsplit_count"] == 1
    w = c.post("/v1/wallets", headers=h, json={"name": "A", "category": "Savings"}).json()["id"]
    c.post("/v1/rules", headers=h, json={"name": "A", "dest_type": "wallet", "wallet_id": w, "method": "fixed", "value": 30_000, "status": "active"})
    prev = c.get("/v1/splits/run-now/preview", headers=h).json()
    assert prev[0]["allocations"][0]["allocated"] == 30_000 * K
    assert c.post("/v1/splits/run-now", headers=h).status_code == 200
    again = c.post("/v1/splits/run-now", headers=h)
    assert again.status_code == 409 and again.json()["detail"]["code"] == "nothing_to_split"
    assert c.get(f"/v1/wallets/{w}", headers=h).json()["balance"] == 30_000 * K


def test_move_to_salary_is_idempotent_and_bounded(env, db):
    h = onboard(env)
    c = env.client
    w = c.post("/v1/wallets", headers=h, json={"name": "A", "category": "Savings"}).json()["id"]
    c.post("/v1/rules", headers=h, json={"name": "A", "dest_type": "wallet", "wallet_id": w, "method": "fixed", "value": 50_000, "status": "active"})
    pay_in(env, 100_000 * K)
    key = {"Idempotency-Key": "abc-123", **h}
    assert c.post(f"/v1/wallets/{w}/move-to-salary", headers=key, json={"amount": 20_000}).status_code == 200
    c.post(f"/v1/wallets/{w}/move-to-salary", headers=key, json={"amount": 20_000})  # same request again
    assert c.get(f"/v1/wallets/{w}", headers=h).json()["balance"] == 30_000 * K
    over = c.post(f"/v1/wallets/{w}/move-to-salary", headers=h, json={"amount": 999_999})
    assert over.status_code == 400 and over.json()["detail"]["code"] == "insufficient_funds"
    assert ledger_balanced(db)


def test_receipts_statements_and_filters(env):
    h = onboard(env)
    build_brief_setup(env, h)
    pay_in(env, 600_000 * K)
    c = env.client
    items = c.get("/v1/transactions?page_size=50", headers=h).json()["items"]
    assert {t["type"] for t in items} == {"salary_in", "wallet_allocation", "beneficiary_transfer"}
    assert len(c.get("/v1/transactions?group=beneficiary", headers=h).json()["items"]) == 2
    assert c.get(f"/v1/transactions/{items[0]['id']}/receipt", headers=h).content[:4] == b"%PDF"
    csv_body = c.get("/v1/statements?format=csv", headers=h).text
    assert "Reference" in csv_body and "600,000.00" in csv_body
    assert c.get("/v1/statements?format=pdf", headers=h).content[:4] == b"%PDF"
