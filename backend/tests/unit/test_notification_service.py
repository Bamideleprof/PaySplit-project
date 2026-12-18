from sqlalchemy import select

from app.models import Job, Notification, User
from app.services import notification_service


def test_notify_queues_one_safe_email_for_deduplicated_event(env, db):
    user = User(
        email="alerts@example.com",
        first_name="<Admin>",
        last_name="Tester",
        password_hash="not-used",
        notification_prefs={"email": True},
    )
    db.add(user)
    db.flush()

    notification_service.notify(
        db,
        user,
        "salary_received",
        "Salary received",
        "Received <script>alert(1)</script> & NGN 10,000.",
        dedupe_key="salary_received:txn-123",
    )
    notification_service.notify(
        db,
        user,
        "salary_received",
        "Duplicate salary received",
        "This duplicate must not create another alert.",
        dedupe_key="salary_received:txn-123",
    )
    db.flush()

    notifications = db.scalars(
        select(Notification).where(Notification.user_id == user.id)
    ).all()
    jobs = db.scalars(
        select(Job).where(Job.type == "send_email")
    ).all()

    assert len(notifications) == 1
    assert len(jobs) == 1
    assert jobs[0].payload["to"] == user.email
    assert "&lt;Admin&gt;" in jobs[0].payload["html"]
    assert "&lt;script&gt;" in jobs[0].payload["html"]
    assert "<script>" not in jobs[0].payload["html"]


def test_notify_respects_email_preference(env, db):
    user = User(
        email="noalerts@example.com",
        first_name="Ada",
        last_name="Obi",
        password_hash="not-used",
        notification_prefs={"email": False},
    )
    db.add(user)
    db.flush()

    notification_service.notify(
        db,
        user,
        "wallet_move",
        "Money moved",
        "Wallet moved to salary account.",
        dedupe_key="wallet_move:txn-456",
    )
    db.flush()

    assert db.scalar(
        select(Notification.id).where(Notification.user_id == user.id)
    ) is not None
    assert db.scalar(select(Job.id).where(Job.type == "send_email")) is None
