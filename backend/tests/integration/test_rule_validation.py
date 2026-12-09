from tests.helpers import onboard


def setup(env):
    h = onboard(env)
    c = env.client
    w1 = c.post("/v1/wallets", headers=h, json={"name": "A", "category": "Savings"}).json()["id"]
    w2 = c.post("/v1/wallets", headers=h, json={"name": "B", "category": "Rent"}).json()["id"]
    return h, w1, w2


def rule(wid, **kw):
    return {"name": "r", "dest_type": "wallet", "wallet_id": wid, "method": "fixed", "value": 1000, "status": "active", **kw}


def test_one_rule_per_destination(env):
    h, w1, _ = setup(env)
    assert env.client.post("/v1/rules", headers=h, json=rule(w1)).status_code == 201
    r = env.client.post("/v1/rules", headers=h, json=rule(w1))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "rule_exists"


def test_percent_total_cannot_exceed_100(env):
    h, w1, w2 = setup(env)
    assert env.client.post("/v1/rules", headers=h, json=rule(w1, method="percent", value=60)).status_code == 201
    r = env.client.post("/v1/rules", headers=h, json=rule(w2, method="percent", value=50))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "percent_over_100"


def test_priority_and_value_bounds(env):
    h, w1, _ = setup(env)
    assert env.client.post("/v1/rules", headers=h, json=rule(w1, priority=11)).status_code == 422
    assert env.client.post("/v1/rules", headers=h, json=rule(w1, value=0)).status_code == 422
    assert env.client.post("/v1/rules", headers=h, json=rule(w1, method="percent", value=101)).status_code == 422


def test_cannot_use_someone_elses_wallet(env):
    h, w1, _ = setup(env)
    h2 = onboard(env, email="other@example.com")
    assert env.client.post("/v1/rules", headers=h2, json=rule(w1)).status_code == 404
    assert env.client.get(f"/v1/wallets/{w1}", headers=h2).status_code == 404
