from app.core.security import create_access_token
from app.models import Transaction, User


def _user(email: str, role: str = "user") -> User:
    return User(
        email=email,
        first_name="Test",
        last_name="Account",
        password_hash="not-used",
        role=role,
        email_verified=True,
        is_active=True,
        notification_prefs={"email": True},
    )


def test_customer_cannot_access_admin_overview(env, db):
    customer = _user("customer@example.com")
    db.add(customer)
    db.commit()

    token = create_access_token(customer.id, customer.role, customer.token_version)
    response = env.client.get(
        "/v1/admin/overview",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


def test_admin_overview_counts_only_successful_salary_credits(env, db):
    admin = _user("admin@example.com", role="admin")
    successful_customer = _user("paid@example.com")
    failed_customer = _user("failed@example.com")
    db.add_all([admin, successful_customer, failed_customer])
    db.flush()

    db.add_all([
        Transaction(
            reference="SAL-ADMIN-SUCCESS",
            user_id=successful_customer.id,
            type="salary_in",
            status="successful",
            amount_kobo=25000000,
            description="Salary received",
            idempotency_key="admin-test-success",
        ),
        Transaction(
            reference="SAL-ADMIN-FAILED",
            user_id=failed_customer.id,
            type="salary_in",
            status="failed",
            amount_kobo=30000000,
            description="Salary credit failed",
            idempotency_key="admin-test-failed",
        ),
    ])
    db.commit()

    token = create_access_token(admin.id, admin.role, admin.token_version)
    response = env.client.get(
        "/v1/admin/overview",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["paid_employees"] == 1
    assert response.json()["total_salary_paid"] == 25000000
