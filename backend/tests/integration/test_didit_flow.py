import hashlib
import hmac
import json
import time

from app.providers.didit import canonical_json
from tests.helpers import onboard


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
    assert post(env, ev).json()["status"] == "ok"
    assert post(env, ev).json()["status"] == "duplicate"


def test_nigerian_users_must_use_bvn_nin(env):
    h = onboard(env, approve=False)
    env.client.post("/v1/kyc/profile", headers=h, json={"country": "Nigeria", "phone": "08034567890"})
    assert env.client.post("/v1/kyc/session", headers=h).json()["detail"]["code"] == "use_bvn_nin"
