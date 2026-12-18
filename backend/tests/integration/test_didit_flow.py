import hashlib
import hmac
import json
import time
import pytest

from sqlalchemy import select

from app.models import WebhookEvent

from app.providers.didit import canonical_json
from tests.helpers import onboard, webhook as paystack_webhook


def signed(payload: dict, secret="didit-secret", ts=None):
    sig = hmac.new(secret.encode(), canonical_json(payload).encode(), hashlib.sha256).hexdigest()
    return {"x-signature-v2": sig, "x-timestamp": str(ts or int(time.time()))}


def post(env, payload, **kw):
    return env.client.post("/v1/webhooks/didit", content=json.dumps(payload).encode(), headers=signed(payload, **kw))


def start(env):
    h = onboard(env, approve=False)
    me = env.client.get("/v1/me", headers=h).json()
    env.client.post("/v1/kyc/profile", headers=h, json={"country": "Ghana", "phone": "+233201234567"})
    r = env.client.post("/v1/kyc/session", headers=h)
    assert r.status_code == 200 and r.json()["url"].startswith("https://verify.didit.me")
    return h, me["id"]


def test_international_hosted_flow_approves_user_and_provisions_account(env):
    h, uid = start(env)
    ev = {"session_id": "SESSION-1", "status": "Approved", "vendor_data": str(uid), "event_id": "evt-1", "webhook_type": "status.updated"}
    assert post(env, ev).json()["status"] == "ok"
    env.drain()
    assert env.client.get("/v1/me", headers=h).json()["kyc_status"] == "approved"
    assert env.client.get("/v1/me", headers=h).json()["salary_account"]["account_number"]


def test_declined_and_in_review_map_to_statuses_and_approval_never_regresses(env):
    h, uid = start(env)
    post(env, {"session_id": "SESSION-1", "status": "In Review", "vendor_data": str(uid), "event_id": "e1"}); env.drain()
    assert env.client.get("/v1/me", headers=h).json()["kyc_status"] == "pending_review"
    post(env, {"session_id": "SESSION-1", "status": "Approved", "vendor_data": str(uid), "event_id": "e2"}); env.drain()
    post(env, {"session_id": "SESSION-1", "status": "Declined", "vendor_data": str(uid), "event_id": "e3"}); env.drain()
    assert env.client.get("/v1/me", headers=h).json()["kyc_status"] == "approved"


def test_didit_webhook_rejects_bad_signature_stale_timestamp_and_duplicates(env):
    h, uid = start(env)
    ev = {"session_id": "SESSION-1", "status": "Approved", "vendor_data": str(uid), "event_id": "evt-9"}
    assert env.client.post("/v1/webhooks/didit", content=json.dumps(ev).encode(), headers={"x-signature-v2": "bad"}).status_code == 401
    assert post(env, ev, ts=int(time.time()) - 3600).status_code == 401

    missing_timestamp = signed(ev)
    missing_timestamp.pop("x-timestamp")
    assert env.client.post(
        "/v1/webhooks/didit",
        content=json.dumps(ev).encode(),
        headers=missing_timestamp,
    ).status_code == 401

    malformed_timestamp = signed(ev)
    malformed_timestamp["x-timestamp"] = "not-a-timestamp"
    assert env.client.post(
        "/v1/webhooks/didit",
        content=json.dumps(ev).encode(),
        headers=malformed_timestamp,
    ).status_code == 401

    future_timestamp = int(time.time()) + 3600
    assert post(env, ev, ts=future_timestamp).status_code == 401
    assert post(env, ev).json()["status"] == "ok"
    assert post(env, ev).json()["status"] == "duplicate"


def test_kyc_expired_requires_reverification_even_after_approval(env):
    h, uid = start(env)

    approved = {
        "session_id": "SESSION-1",
        "status": "Approved",
        "vendor_data": str(uid),
        "event_id": "kyc-expiry-approved",
    }
    assert post(env, approved).status_code == 200
    env.drain()

    assert env.client.get("/v1/me", headers=h).json()["kyc_status"] == "approved"

    expired = {
        "session_id": "SESSION-1",
        "status": "Kyc Expired",
        "vendor_data": str(uid),
        "event_id": "kyc-document-expired",
    }
    assert post(env, expired).status_code == 200
    env.drain()

    assert env.client.get("/v1/me", headers=h).json()["kyc_status"] == "action_required"


def test_didit_session_expired_is_distinguished_from_kyc_expired():
    from app.providers.didit import DiditProvider

    provider = DiditProvider()

    session_expired = provider.parse_webhook({
        "session_id": "SESSION-EXPIRED",
        "status": "Expired",
    })
    kyc_expired = provider.parse_webhook({
        "session_id": "SESSION-KYC-EXPIRED",
        "status": "Kyc Expired",
    })

    assert session_expired.status == "expired"
    assert kyc_expired.status == "kyc_expired"


def test_nigerian_users_must_use_bvn_nin(env):
    h = onboard(env, approve=False)
    env.client.post("/v1/kyc/profile", headers=h, json={"country": "Nigeria", "phone": "08034567890"})
    assert env.client.post("/v1/kyc/session", headers=h).json()["detail"]["code"] == "use_bvn_nin"



def test_same_event_id_is_allowed_across_different_providers(env, db):
    _, uid = start(env)

    shared_event_id = "charge.success:PAY-SHARED-REF"

    # Paystack receives this event ID first.
    paystack_response = paystack_webhook(
        env,
        "charge.success",
        {
            "id": "PAY-SHARED-REF",
            "reference": "PAY-SHARED-REF",
            "amount": 10000,
            "status": "success",
            "currency": "NGN",
            "channel": "dedicated_nuban",
            "authorization": {
                "receiver_bank_account_number": "1029384756",
            },
        },
    )
    assert paystack_response.status_code == 200
    assert paystack_response.json()["status"] == "ok"

    # Didit uses exactly the same event ID.
    didit_event = {
        "session_id": "SESSION-SHARED",
        "status": "Approved",
        "vendor_data": str(uid),
        "event_id": shared_event_id,
    }

    didit_response = post(env, didit_event)
    assert didit_response.status_code == 200
    assert didit_response.json()["status"] == "ok"

    # Each provider's own replay must still be rejected.
    assert paystack_webhook(
        env,
        "charge.success",
        {
            "id": "PAY-SHARED-REF",
            "reference": "PAY-SHARED-REF",
            "amount": 10000,
            "status": "success",
            "currency": "NGN",
            "channel": "dedicated_nuban",
            "authorization": {
                "receiver_bank_account_number": "1029384756",
            },
        },
    ).json()["status"] == "duplicate"

    assert post(env, didit_event).json()["status"] == "duplicate"

    events = db.scalars(
        select(WebhookEvent).where(
            WebhookEvent.event_id == shared_event_id
        )
    ).all()

    assert len(events) == 2
    assert {event.provider for event in events} == {"paystack", "didit"}


def test_didit_webhook_does_not_acknowledge_unrelated_integrity_error(
    env, monkeypatch
):
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    from app.models import WebhookEvent

    original_flush = Session.flush

    def fail_webhook_insert(self, objects=None):
        if any(isinstance(obj, WebhookEvent) for obj in self.new):
            raise IntegrityError(
                "INSERT",
                {},
                Exception("FOREIGN KEY constraint failed"),
            )
        return original_flush(self, objects)

    monkeypatch.setattr(Session, "flush", fail_webhook_insert)

    event = {
        "session_id": "SESSION-DB-ERROR",
        "status": "Approved",
        "vendor_data": "123",
        "event_id": "evt-db-error",
    }

    with pytest.raises(IntegrityError):
        post(env, event)

def test_didit_fallback_event_id_distinguishes_webhook_types():
    from app.providers.didit import DiditProvider

    provider = DiditProvider()

    status_event = {
        "session_id": "SESSION-IDENTITY",
        "status": "Approved",
        "webhook_type": "status.updated",
    }
    data_event = {
        "session_id": "SESSION-IDENTITY",
        "status": "Approved",
        "webhook_type": "data.updated",
    }

    status_result = provider.parse_webhook(status_event)
    data_result = provider.parse_webhook(data_event)

    assert status_result.event_id != data_result.event_id


def test_didit_fallback_event_id_is_deterministic_and_bounded():
    from app.providers.didit import DiditProvider

    provider = DiditProvider()
    event = {
        "session_id": "SESSION-IDENTITY",
        "status": "Approved",
        "webhook_type": "status.updated",
    }

    first = provider.parse_webhook(event)
    second = provider.parse_webhook(event.copy())

    assert first.event_id == second.event_id
    assert len(first.event_id) <= 150


def test_didit_explicit_event_id_is_preserved():
    from app.providers.didit import DiditProvider

    provider = DiditProvider()
    event = {
        "session_id": "SESSION-IDENTITY",
        "status": "Approved",
        "webhook_type": "status.updated",
        "event_id": "didit-event-123",
    }

    result = provider.parse_webhook(event)

    assert result.event_id == "didit-event-123"

def test_paystack_collection_webhook_stores_minimal_payload(env, db):
    payload = {
        "id": "PAYSTACK-PRIVACY-1",
        "reference": "PAYSTACK-REF-PRIVACY-1",
        "amount": 12345,
        "status": "success",
        "currency": "NGN",
        "channel": "dedicated_nuban",
        "authorization": {
            "receiver_bank_account_number": "1029384756",
            "bin": "123456",
            "last4": "1234",
        },
        "dedicated_account": {
            "account_number": "1029384756",
            "account_name": "Ada Obi",
        },
        "customer": {
            "customer_code": "CUS_PRIVACY_1",
            "email": "private@example.com",
            "first_name": "Ada",
            "last_name": "Obi",
            "phone": "+2348030000000",
        },
    }

    response = paystack_webhook(env, "charge.success", payload)
    assert response.status_code == 200

    row = db.scalar(
        select(WebhookEvent).where(
            WebhookEvent.event_id == "charge.success:PAYSTACK-PRIVACY-1"
        )
    )
    assert row is not None
    assert row.provider == "paystack"
    assert row.payload == {
        "event": "charge.success",
        "data": {
            "id": "PAYSTACK-PRIVACY-1",
            "reference": "PAYSTACK-REF-PRIVACY-1",
            "amount": 12345,
            "channel": "dedicated_nuban",
            "status": "success",
            "currency": "NGN",
            "customer": {"customer_code": "CUS_PRIVACY_1"},
            "authorization": {
                "receiver_bank_account_number": "1029384756"
            },
            "dedicated_account": {
                "account_number": "1029384756"
            },
        },
    }


def test_paystack_disbursement_webhook_stores_minimal_payload(env, db):
    payload = {
        "id": "PAYOUT-PRIVACY-1",
        "reference": "MNFY-DISB-PRIVACY-1",
        "amount": 5000,
        "status": "failed",
        "reason": "Insufficient balance",
        "transaction_description": "Unneeded provider detail",
        "recipient": {
            "details": {
                "account_number": "0123456789",
                "account_name": "Private Person",
            }
        },
    }

    response = paystack_webhook(env, "transfer.failed", payload)
    assert response.status_code == 200

    row = db.scalar(
        select(WebhookEvent).where(
            WebhookEvent.event_id == "transfer.failed:PAYOUT-PRIVACY-1"
        )
    )
    assert row is not None
    assert row.provider == "paystack"
    assert row.payload == {
        "event": "transfer.failed",
        "data": {
            "id": "PAYOUT-PRIVACY-1",
            "reference": "MNFY-DISB-PRIVACY-1",
            "amount": 5000,
            "reason": "Insufficient balance",
        },
    }
