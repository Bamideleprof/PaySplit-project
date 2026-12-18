from sqlalchemy import func, select

from app.core.security import create_access_token
from app.models import AdminPayin, AuditLog, SplitRun, Transaction, User
from tests.helpers import onboard, webhook


def _admin(db, email="payin-admin@example.com"):
    admin = User(
        email=email,
        first_name="Pay",
        last_name="Admin",
        password_hash="not-used",
        role="admin",
        email_verified=True,
        is_active=True,
        notification_prefs={"email": True},
    )
    db.add(admin)
    db.commit()
    return admin


def _admin_headers(admin):
    token = create_access_token(admin.id, admin.role, admin.token_version)
    return {"Authorization": f"Bearer {token}"}


def _customer_id(db):
    customer_id = db.scalar(
        select(User.id).where(User.email == "ada@example.com")
    )
    # End the SQLite read transaction before API/webhook writes
    # run through the TestClient's separate connection.
    db.commit()
    return customer_id


def _salary_credit(env, amount_kobo, reference):
    response = webhook(
        env,
        "charge.success",
        {
            "id": reference,
            "reference": reference,
            "amount": amount_kobo,
            "status": "success",
            "currency": "NGN",
            "channel": "dedicated_nuban",
            "authorization": {
                "receiver_bank_account_number": "1029384756",
            },
            "customer": {"customer_code": "CUS_1"},
        },
    )
    env.drain()
    return response


def _start_payin(env, admin, customer_id, amount_naira):
    return env.client.post(
        f"/v1/admin/users/{customer_id}/payin",
        headers=_admin_headers(admin),
        json={"amount": amount_naira},
    )


def _reconcile_payin(env, admin, payin_id, transaction_id):
    return env.client.post(
        f"/v1/admin/payins/{payin_id}/reconcile",
        headers=_admin_headers(admin),
        json={"transaction_id": transaction_id},
    )

def test_admin_can_initiate_payin_and_audit_it(env, db):
    onboard(env)
    admin = _admin(db)
    customer_id = _customer_id(db)

    response = _start_payin(env, admin, customer_id, 1250)

    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == "pending"
    assert data["amount_kobo"] == 125000
    assert data["payin_id"]

    payin = db.get(AdminPayin, data["payin_id"])
    assert payin is not None
    assert payin.admin_id == admin.id
    assert payin.user_id == customer_id
    assert payin.status == "pending"
    assert payin.transaction_id is None

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == "admin.payin_initiated",
            AuditLog.target_id == str(payin.id),
        )
    )
    assert audit is not None
    assert audit.actor_id == admin.id
    assert audit.meta["user_id"] == customer_id
    assert audit.meta["amount_kobo"] == 125000


def test_payin_remains_pending_until_provider_confirms(env, db):
    onboard(env)
    admin = _admin(db)
    customer_id = _customer_id(db)

    response = _start_payin(env, admin, customer_id, 2000)
    assert response.status_code == 200, response.text
    payin_id = response.json()["payin_id"]

    status_response = env.client.get(
        f"/v1/admin/payins/{payin_id}",
        headers=_admin_headers(admin),
    )

    assert status_response.status_code == 200
    assert status_response.json()["status"] == "pending"
    assert status_response.json()["transaction_id"] is None
    assert db.get(AdminPayin, payin_id).status == "pending"



def test_verified_salary_credit_requires_admin_reconciliation(env, db):
    onboard(env)
    admin = _admin(db)
    customer_id = _customer_id(db)

    start_response = _start_payin(env, admin, customer_id, 3000)
    assert start_response.status_code == 200, start_response.text
    payin_id = start_response.json()["payin_id"]

    credit_response = _salary_credit(
        env, amount_kobo=300000,
        reference="ADMIN-PAYIN-CONFIRM-001",
    )
    assert credit_response.status_code == 200, credit_response.text

    db.expire_all()
    payin = db.get(AdminPayin, payin_id)
    assert payin.status == "review_required"
    assert payin.transaction_id is None
    assert payin.candidate_provider_reference == "ADMIN-PAYIN-CONFIRM-001"
    assert payin.provider_reference is None
    assert payin.confirmed_by is None
    assert payin.confirmed_at is None

    transaction = db.scalar(
        select(Transaction).where(
            Transaction.provider_reference == "ADMIN-PAYIN-CONFIRM-001"
        )
    )
    assert transaction is not None
    assert transaction.user_id == customer_id
    assert transaction.amount_kobo == 300000
    assert transaction.status == "successful"

    admin_id = admin.id
    transaction_id = transaction.id
    headers = _admin_headers(admin)

    db.close()
    response = env.client.post(
        f"/v1/admin/payins/{payin_id}/reconcile",
        headers=headers,
        json={"transaction_id": transaction_id},
    )
    assert response.status_code == 200, response.text

    db.expire_all()
    payin = db.get(AdminPayin, payin_id)
    assert payin.status == "confirmed"
    assert payin.transaction_id == transaction_id
    assert payin.provider_reference == "ADMIN-PAYIN-CONFIRM-001"
    assert payin.confirmed_by == admin_id
    assert payin.confirmed_at is not None

    status_response = env.client.get(
        f"/v1/admin/payins/{payin_id}",
        headers=headers,
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "confirmed"
    assert status_response.json()["transaction_id"] == transaction.id

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.action == "admin.payin_reconciled",
            AuditLog.target_id == str(payin_id),
        )
    )
    assert audit is not None
    assert audit.actor_id == admin.id


def test_duplicate_provider_webhook_does_not_create_second_salary_or_split(
    env, db
):
    onboard(env)
    admin = _admin(db)
    customer_id = _customer_id(db)

    start_response = _start_payin(env, admin, customer_id, 4500)
    assert start_response.status_code == 200, start_response.text
    payin_id = start_response.json()["payin_id"]

    first = _salary_credit(
        env, amount_kobo=450000,
        reference="ADMIN-PAYIN-DUPLICATE-001",
    )
    assert first.status_code == 200, first.text

    db.expire_all()
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.user_id == customer_id,
            Transaction.provider_reference == "ADMIN-PAYIN-DUPLICATE-001",
        )
    )
    assert transaction is not None

    transaction_count_before = db.scalar(
        select(func.count()).select_from(Transaction).where(
            Transaction.user_id == customer_id,
            Transaction.provider_reference == "ADMIN-PAYIN-DUPLICATE-001",
        )
    )
    split_count_before = db.scalar(
        select(func.count()).select_from(SplitRun).where(
            SplitRun.salary_transaction_id == transaction.id
        )
    )

    second = _salary_credit(
        env, amount_kobo=450000,
        reference="ADMIN-PAYIN-DUPLICATE-001",
    )
    assert second.status_code == 200, second.text

    db.expire_all()
    transaction_count_after = db.scalar(
        select(func.count()).select_from(Transaction).where(
            Transaction.user_id == customer_id,
            Transaction.provider_reference == "ADMIN-PAYIN-DUPLICATE-001",
        )
    )
    split_count_after = db.scalar(
        select(func.count()).select_from(SplitRun).where(
            SplitRun.salary_transaction_id == transaction.id
        )
    )

    assert transaction_count_before == 1
    assert transaction_count_after == 1
    assert split_count_after == split_count_before

    payin = db.get(AdminPayin, payin_id)
    assert payin.status == "review_required"
    assert payin.transaction_id is None
    assert payin.candidate_provider_reference == "ADMIN-PAYIN-DUPLICATE-001"
    assert payin.provider_reference is None

    admin_id = admin.id
    transaction_id = transaction.id
    headers = _admin_headers(admin)

    db.close()

    response = env.client.post(
        f"/v1/admin/payins/{payin_id}/reconcile",
        headers=headers,
        json={"transaction_id": transaction_id},
    )
    assert response.status_code == 200, response.text

    db.expire_all()
    confirmed_payin = db.get(AdminPayin, payin_id)
    assert confirmed_payin.status == "confirmed"
    assert confirmed_payin.transaction_id == transaction_id
    assert confirmed_payin.confirmed_by == admin_id


def test_multiple_matching_payins_are_marked_ambiguous(env, db):
    onboard(env)
    admin = _admin(db)
    second_admin = _admin(
        db, email="payin-admin-second@example.com"
    )
    customer_id = _customer_id(db)

    first = _start_payin(env, admin, customer_id, 5000)
    second = _start_payin(env, second_admin, customer_id, 5000)

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text

    first_id = first.json()["payin_id"]
    second_id = second.json()["payin_id"]

    credit_response = _salary_credit(
        env, amount_kobo=500000,
        reference="ADMIN-PAYIN-AMBIGUOUS-001",
    )
    assert credit_response.status_code == 200, credit_response.text

    db.expire_all()
    first_payin = db.get(AdminPayin, first_id)
    second_payin = db.get(AdminPayin, second_id)

    for payin in (first_payin, second_payin):
        assert payin.status == "ambiguous"
        assert payin.transaction_id is None
        assert payin.candidate_provider_reference == (
            "ADMIN-PAYIN-AMBIGUOUS-001"
        )
        assert payin.provider_reference is None

    transaction = db.scalar(
        select(Transaction).where(
            Transaction.provider_reference == "ADMIN-PAYIN-AMBIGUOUS-001"
        )
    )
    assert transaction is not None
    assert transaction.user_id == customer_id
    assert transaction.amount_kobo == 500000

    admin_id = admin.id
    transaction_id = transaction.id
    headers = _admin_headers(admin)

    db.close()

    first_response = env.client.post(
        f"/v1/admin/payins/{first_id}/reconcile",
        headers=headers,
        json={"transaction_id": transaction_id},
    )
    assert first_response.status_code == 200, first_response.text

    db.expire_all()
    first_payin = db.get(AdminPayin, first_id)
    second_payin = db.get(AdminPayin, second_id)

    assert first_payin.status == "confirmed"
    assert first_payin.transaction_id == transaction_id
    assert first_payin.provider_reference == "ADMIN-PAYIN-AMBIGUOUS-001"
    assert first_payin.confirmed_by == admin_id

    db.close()

    second_response = env.client.post(
        f"/v1/admin/payins/{second_id}/reconcile",
        headers=headers,
        json={"transaction_id": transaction_id},
    )
    assert second_response.status_code == 409, second_response.text

    db.expire_all()
    second_payin = db.get(AdminPayin, second_id)
    assert second_payin.status == "ambiguous"
    assert second_payin.transaction_id is None
    assert second_payin.provider_reference is None

def test_ordinary_salary_credit_works_without_admin_payin(env, db):
    onboard(env)
    customer_id = _customer_id(db)

    credit_response = _salary_credit(
        env,
        amount_kobo=175000,
        reference="ORDINARY-SALARY-CREDIT-001",
    )
    assert credit_response.status_code == 200, credit_response.text

    transaction = db.scalar(
        select(Transaction).where(
            Transaction.provider_reference == "ORDINARY-SALARY-CREDIT-001"
        )
    )
    assert transaction is not None
    assert transaction.user_id == customer_id
    assert transaction.amount_kobo == 175000

    payin_count = db.scalar(
        select(func.count())
        .select_from(AdminPayin)
        .where(AdminPayin.user_id == customer_id)
    )
    assert payin_count == 0


def test_customer_cannot_initiate_or_read_admin_payin(env, db):
    customer_headers = onboard(env)
    admin = _admin(db)
    customer_id = _customer_id(db)

    start_response = env.client.post(
        f"/v1/admin/users/{customer_id}/payin",
        headers=customer_headers,
        json={"amount": 1000},
    )
    assert start_response.status_code == 403

    status_response = env.client.get(
        "/v1/admin/payins/1",
        headers=customer_headers,
    )
    assert status_response.status_code == 403


def test_admin_gets_404_for_missing_payin(env, db):
    admin = _admin(db)

    response = env.client.get(
        "/v1/admin/payins/999999",
        headers=_admin_headers(admin),
    )

    assert response.status_code == 404


def test_admin_user_detail_separates_settlements_from_customer_transactions(
    env, db
):
    onboard(env)
    admin = _admin(db)
    customer_id = _customer_id(db)

    records = [
        Transaction(
            reference="ADMIN-DETAIL-SALARY-001",
            user_id=customer_id,
            type="salary_in",
            status="successful",
            amount_kobo=60000000,
            description="Salary received",
            idempotency_key="admin-detail-salary-001",
        ),
        Transaction(
            reference="ADMIN-DETAIL-TRANSFER-001",
            user_id=customer_id,
            type="beneficiary_transfer",
            status="successful",
            amount_kobo=10000000,
            description="Transfer to beneficiary",
            idempotency_key="admin-detail-transfer-001",
        ),
        Transaction(
            reference="ADMIN-DETAIL-SETTLEMENT-001",
            user_id=customer_id,
            type="settlement",
            status="successful",
            amount_kobo=10000000,
            description="Settlement for transfer",
            idempotency_key="admin-detail-settlement-001",
        ),
        Transaction(
            reference="ADMIN-DETAIL-REVERSAL-001",
            user_id=customer_id,
            type="reversal",
            status="successful",
            amount_kobo=10000000,
            description="Bank reversal",
            idempotency_key="admin-detail-reversal-001",
        ),
    ]
    db.add_all(records)
    db.commit()

    response = env.client.get(
        f"/v1/admin/users/{customer_id}",
        headers=_admin_headers(admin),
    )

    assert response.status_code == 200, response.text
    data = response.json()

    customer_references = {
        transaction["reference"]
        for transaction in data["transactions"]
    }
    internal_references = {
        transaction["reference"]
        for transaction in data["internal_transactions"]
    }

    assert "ADMIN-DETAIL-SALARY-001" in customer_references
    assert "ADMIN-DETAIL-TRANSFER-001" in customer_references
    assert "ADMIN-DETAIL-REVERSAL-001" in customer_references
    assert "ADMIN-DETAIL-SETTLEMENT-001" not in customer_references

    assert internal_references == {"ADMIN-DETAIL-SETTLEMENT-001"}
