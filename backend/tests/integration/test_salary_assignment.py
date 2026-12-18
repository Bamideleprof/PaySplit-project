import pytest

from sqlalchemy import func, select

from app.models import Notification, SalaryAccount, User
from app.providers.base import (
    ProviderUnavailable,
    SalaryAccountInfo,
)
from app.services import salary_service
from tests.helpers import onboard


def _get_ada(db):
    user = db.scalar(select(User).where(User.email == "ada@example.com"))
    assert user is not None

    account = db.scalar(
        select(SalaryAccount).where(SalaryAccount.user_id == user.id)
    )
    assert account is not None

    return user, account


def _account_ready_count(db, user_id):
    return db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.kind == "account_ready",
        )
    )


def test_provisioning_active_account_is_idempotent(env, db, monkeypatch):
    onboard(env)
    user, account = _get_ada(db)

    notifications_before = _account_ready_count(db, user.id)
    create_calls = 0

    def unexpected_create(customer_code):
        nonlocal create_calls
        create_calls += 1
        raise AssertionError("An active account must not be created again")

    monkeypatch.setattr(
        env.pay,
        "create_dedicated_account",
        unexpected_create,
    )

    result = salary_service.provision(db, user)

    assert result.status == "active"
    assert create_calls == 0
    assert _account_ready_count(db, user.id) == notifications_before


def test_uncertain_provider_timeout_is_reconciled_without_recreating(
    env, db, monkeypatch
):
    onboard(env)
    user, account = _get_ada(db)

    # Simulate a pending local account before its provider customer is linked.
    account.status = "pending"
    account.provider_customer_code = None
    account.dedicated_account_requested = False
    account.account_number = None
    account.account_name = None
    account.bank_name = None
    db.commit()

    lookup_calls = 0
    create_calls = 0

    def lookup_after_timeout(customer_code):
        nonlocal lookup_calls
        lookup_calls += 1

        if lookup_calls == 1:
            return SalaryAccountInfo(customer_code, "pending")

        # The provider accepted the first request despite the lost response.
        return SalaryAccountInfo(
            customer_code,
            "active",
            "5556667778",
            "Ada Obi",
            "Test Bank",
        )

    def create_then_timeout(customer_code):
        nonlocal create_calls
        create_calls += 1
        raise ProviderUnavailable("Simulated timeout after provider acceptance")

    monkeypatch.setattr(
        env.pay,
        "get_dedicated_account",
        lookup_after_timeout,
    )
    monkeypatch.setattr(
        env.pay,
        "create_dedicated_account",
        create_then_timeout,
    )

    with pytest.raises(ProviderUnavailable):
        salary_service.provision(db, user)

    db.refresh(account)

    # The customer code must be committed before the uncertain provider call.
    assert account.provider_customer_code == "CUS_1"
    assert account.status == "pending"
    assert account.dedicated_account_requested is True
    assert create_calls == 1

    # A retry reconciles by lookup and must not issue another create request.
    result = salary_service.provision(db, user)
    db.refresh(account)

    assert result.status == "active"
    assert account.account_number == "5556667778"
    assert account.dedicated_account_requested is True
    assert lookup_calls == 2
    assert create_calls == 1
    assert _account_ready_count(db, user.id) == 2


def test_lookup_timeout_before_creation_does_not_mark_request_sent(
    env, db, monkeypatch
):
    onboard(env)
    user, account = _get_ada(db)

    account.status = "pending"
    account.provider_customer_code = None
    account.dedicated_account_requested = False
    account.account_number = None
    account.account_name = None
    account.bank_name = None
    db.commit()

    lookup_calls = 0
    create_calls = 0

    def lookup_then_pending(customer_code):
        nonlocal lookup_calls
        lookup_calls += 1
        if lookup_calls == 1:
            raise ProviderUnavailable("Simulated lookup timeout")
        return SalaryAccountInfo(customer_code, "pending")

    def create_active(customer_code):
        nonlocal create_calls
        create_calls += 1
        return SalaryAccountInfo(
            customer_code, "active", "5556667778", "Ada Obi", "Test Bank"
        )

    monkeypatch.setattr(env.pay, "get_dedicated_account", lookup_then_pending)
    monkeypatch.setattr(env.pay, "create_dedicated_account", create_active)

    with pytest.raises(ProviderUnavailable):
        salary_service.provision(db, user)

    db.refresh(account)
    assert account.dedicated_account_requested is False
    assert create_calls == 0

    result = salary_service.provision(db, user)
    db.refresh(account)

    assert result.status == "active"
    assert account.dedicated_account_requested is True
    assert lookup_calls == 2
    assert create_calls == 1


def test_definitive_creation_rejection_allows_a_later_retry(
    env, db, monkeypatch
):
    from app.providers.base import ProviderError

    onboard(env)
    user, account = _get_ada(db)

    account.status = "pending"
    account.provider_customer_code = None
    account.dedicated_account_requested = False
    account.account_number = None
    account.account_name = None
    account.bank_name = None
    db.commit()

    create_calls = 0

    def lookup_pending(customer_code):
        return SalaryAccountInfo(customer_code, "pending")

    def reject_then_create(customer_code):
        nonlocal create_calls
        create_calls += 1
        if create_calls == 1:
            raise ProviderError("Simulated definitive provider rejection")
        return SalaryAccountInfo(
            customer_code, "active", "5556667778", "Ada Obi", "Test Bank"
        )

    monkeypatch.setattr(env.pay, "get_dedicated_account", lookup_pending)
    monkeypatch.setattr(env.pay, "create_dedicated_account", reject_then_create)

    with pytest.raises(ProviderError):
        salary_service.provision(db, user)

    db.refresh(account)
    assert account.dedicated_account_requested is False
    assert account.status == "pending"

    result = salary_service.provision(db, user)
    db.refresh(account)

    assert result.status == "active"
    assert account.dedicated_account_requested is True
    assert create_calls == 2


