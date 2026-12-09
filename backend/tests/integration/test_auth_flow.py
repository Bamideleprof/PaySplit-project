from tests.helpers import onboard, otp_from


def test_register_verify_login(env):
    h = onboard(env, approve=False)
    me = env.client.get("/v1/me", headers=h).json()
    assert me["email_verified"] and me["kyc_status"] == "not_started" and me["tier"] == 1
    assert env.client.post("/v1/auth/login", json={"email": "ada@example.com", "password": "Passw0rdX"}).status_code == 200
    assert env.client.post("/v1/auth/login", json={"email": "ada@example.com", "password": "wrong"}).status_code == 401


def test_unverified_cannot_login_and_wrong_code_rejected(env):
    c = env.client
    c.post("/v1/auth/register", json={"first_name": "A", "last_name": "B", "email": "x@example.com", "password": "Passw0rdX", "confirm_password": "Passw0rdX"})
    env.drain()
    assert c.post("/v1/auth/login", json={"email": "x@example.com", "password": "Passw0rdX"}).json()["detail"]["code"] == "email_not_verified"
    assert c.post("/v1/auth/verify-email", json={"email": "x@example.com", "code": "000000"}).status_code == 400


def test_duplicate_registration_is_safe(env):
    onboard(env, approve=False)
    r = env.client.post("/v1/auth/register", json={"first_name": "A", "last_name": "B", "email": "ada@example.com",
                                                     "password": "Passw0rdX", "confirm_password": "Passw0rdX"})
    assert r.status_code == 202  # same answer as a new signup: no account enumeration


def test_weak_or_mismatched_password(env):
    bad = {"first_name": "A", "last_name": "B", "email": "y@example.com"}
    assert env.client.post("/v1/auth/register", json={**bad, "password": "weakpass1", "confirm_password": "weakpass1"}).status_code == 422
    assert env.client.post("/v1/auth/register", json={**bad, "password": "Passw0rdX", "confirm_password": "Different1"}).status_code == 422


def test_password_reset(env):
    onboard(env, approve=False)
    env.client.post("/v1/auth/forgot-password", json={"email": "ada@example.com"})
    env.drain()
    r = env.client.post("/v1/auth/reset-password", json={"email": "ada@example.com", "code": otp_from(env.emails), "new_password": "NewPassw0rd1"})
    assert r.status_code == 200
    assert env.client.post("/v1/auth/login", json={"email": "ada@example.com", "password": "NewPassw0rd1"}).status_code == 200
