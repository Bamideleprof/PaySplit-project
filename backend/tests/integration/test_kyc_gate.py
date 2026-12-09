from tests.helpers import onboard, pay_in


def test_draft_allowed_but_activation_and_money_actions_blocked_before_kyc(env):
    h = onboard(env, approve=False)
    c = env.client
    w = c.post("/v1/wallets", headers=h, json={"name": "Trip", "category": "Travel"}).json()
    draft = c.post("/v1/rules", headers=h, json={"name": "Trip", "dest_type": "wallet", "wallet_id": w["id"], "method": "fixed", "value": 1000, "status": "draft"})
    assert draft.status_code == 201
    act = c.post("/v1/rules", headers=h, json={"name": "x", "dest_type": "wallet", "wallet_id": w["id"], "method": "fixed", "value": 1000, "status": "active"})
    assert act.status_code in (403, 409)
    assert c.patch(f"/v1/rules/{draft.json()['id']}/status", headers=h, json={"status": "active"}).json()["detail"]["code"] == "kyc_required"
    assert c.post("/v1/splits/run-now", headers=h).json()["detail"]["code"] == "kyc_required"
    assert c.post(f"/v1/wallets/{w['id']}/move-to-salary", headers=h, json={"amount": 10}).json()["detail"]["code"] == "kyc_required"
    assert c.post("/v1/salary/account", headers=h).json()["detail"]["code"] == "kyc_required"


def test_kyc_requires_profile_then_identity_then_liveness(env):
    h = onboard(env, approve=False)
    c = env.client
    assert c.post("/v1/kyc/identity", headers=h, json={"id_type": "bvn", "id_number": "22222222222"}).status_code == 409
    c.post("/v1/kyc/profile", headers=h, json={"country": "Nigeria", "phone": "08034567890"})
    assert c.post("/v1/kyc/liveness", headers=h, json={"id_number": "22222222222", "selfie_image": "A" * 200}).status_code == 409
    assert c.get("/v1/me", headers=h).json()["phone"] == "+2348034567890"


def test_customer_cannot_reach_admin(env):
    h = onboard(env)
    assert env.client.get("/v1/admin/overview", headers=h).status_code == 403
    assert env.client.get("/v1/admin/overview").status_code == 401
