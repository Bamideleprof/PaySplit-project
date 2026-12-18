from datetime import timedelta

from app.services import auth_service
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



def test_password_reset_revokes_old_token(env):
    c = env.client

    # Register, verify email and obtain a valid access token.
    old_headers = onboard(env, approve=False)

    # Confirm the old token works before the password reset.
    response = c.get("/v1/me", headers=old_headers)
    assert response.status_code == 200

    # Request a password reset.
    response = c.post(
        "/v1/auth/forgot-password",
        json={"email": "ada@example.com"},
    )
    assert response.status_code == 202
    env.drain()

    # Reset the password using the emailed OTP.
    response = c.post(
        "/v1/auth/reset-password",
        json={
            "email": "ada@example.com",
            "code": otp_from(env.emails),
            "new_password": "NewPassw0rd1",
        },
    )
    assert response.status_code == 200

    # The old token must now be rejected.
    response = c.get("/v1/me", headers=old_headers)
    assert response.status_code == 401

    # The new password must allow login.
    response = c.post(
        "/v1/auth/login",
        json={
            "email": "ada@example.com",
            "password": "NewPassw0rd1",
        },
    )
    assert response.status_code == 200

    # The newly issued token must work.
    new_headers = {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }
    response = c.get("/v1/me", headers=new_headers)
    assert response.status_code == 200


def test_expired_otp_is_rejected(env, monkeypatch):
    c = env.client

    c.post("/v1/auth/register", json={
        "first_name": "A",
        "last_name": "B",
        "email": "expired@example.com",
        "password": "Passw0rdX",
        "confirm_password": "Passw0rdX",
    })
    env.drain()

    code = otp_from(env.emails)

    original_now = auth_service._now
    monkeypatch.setattr(
        auth_service,
        "_now",
        lambda: original_now() + timedelta(minutes=11),
    )

    response = c.post("/v1/auth/verify-email", json={
        "email": "expired@example.com",
        "code": code,
    })

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_code"


def test_otp_maximum_failed_attempts(env):
    c = env.client

    c.post("/v1/auth/register", json={
        "first_name": "A",
        "last_name": "B",
        "email": "attempts@example.com",
        "password": "Passw0rdX",
        "confirm_password": "Passw0rdX",
    })
    env.drain()

    actual_code = otp_from(env.emails)
    wrong_code = "000000" if actual_code != "000000" else "000001"

    for _ in range(5):
        response = c.post("/v1/auth/verify-email", json={
            "email": "attempts@example.com",
            "code": wrong_code,
        })
        assert response.status_code == 400

    response = c.post("/v1/auth/verify-email", json={
        "email": "attempts@example.com",
        "code": actual_code,
    })

    assert response.status_code == 429
    assert response.json()["detail"]["code"] == "too_many_attempts"


def test_used_otp_cannot_be_reused(env):
    c = env.client

    c.post("/v1/auth/register", json={
        "first_name": "A",
        "last_name": "B",
        "email": "reuse@example.com",
        "password": "Passw0rdX",
        "confirm_password": "Passw0rdX",
    })
    env.drain()

    code = otp_from(env.emails)

    first = c.post("/v1/auth/verify-email", json={
        "email": "reuse@example.com",
        "code": code,
    })
    assert first.status_code == 200

    second = c.post("/v1/auth/verify-email", json={
        "email": "reuse@example.com",
        "code": code,
    })

    assert second.status_code == 400



def test_previous_otp_stays_invalid_after_new_otp_is_used(env, monkeypatch):
    from datetime import timedelta
    from app.services import auth_service

    c = env.client
    email = "otp-history@example.com"

    # Register and obtain the first OTP.
    c.post("/v1/auth/register", json={
        "first_name": "A",
        "last_name": "B",
        "email": email,
        "password": "Passw0rdX",
        "confirm_password": "Passw0rdX",
    })
    env.drain()
    first_code = otp_from(env.emails)

    # Move time forward beyond the 60-second resend cooldown.
    original_now = auth_service._now
    monkeypatch.setattr(
        auth_service,
        "_now",
        lambda: original_now() + timedelta(seconds=61),
    )

    # Request a replacement OTP.
    response = c.post("/v1/auth/resend-code", json={"email": email})
    assert response.status_code == 202
    env.drain()
    second_code = otp_from(env.emails)

    assert second_code != first_code

    # Restore real time before verifying.
    monkeypatch.setattr(auth_service, "_now", original_now)

    # Verify using the replacement code.
    response = c.post("/v1/auth/verify-email", json={
        "email": email,
        "code": second_code,
    })
    assert response.status_code == 200

    # The original code must remain invalid.
    response = c.post("/v1/auth/verify-email", json={
        "email": email,
        "code": first_code,
    })
    assert response.status_code == 400

def test_password_change_revokes_old_token(env):
    c = env.client
    old_headers = onboard(env, approve=False)

    assert c.get("/v1/me", headers=old_headers).status_code == 200

    response = c.post(
        "/v1/me/change-password",
        headers=old_headers,
        json={
            "current_password": "Passw0rdX",
            "new_password": "NewPassw0rd1",
        },
    )

    assert response.status_code == 200, response.text
    assert c.get("/v1/me", headers=old_headers).status_code == 401

    response = c.post(
        "/v1/auth/login",
        json={
            "email": "ada@example.com",
            "password": "NewPassw0rd1",
        },
    )

    assert response.status_code == 200

    new_headers = {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }
    assert c.get("/v1/me", headers=new_headers).status_code == 200


def test_password_over_72_bytes_is_rejected(env):
    password = "A" * 36 + "a" * 36 + "1"

    response = env.client.post(
        "/v1/auth/register",
        json={
            "first_name": "A",
            "last_name": "B",
            "email": "longpassword@example.com",
            "password": password,
            "confirm_password": password,
        },
    )

    assert response.status_code == 422


def test_role_changes_revoke_old_tokens(env, db):
    from app.models import User
    from app.core.security import create_access_token

    customer_headers = onboard(env, approve=False)
    user = db.query(User).filter_by(email="ada@example.com").one()

    # Promote the customer to admin.
    user.role = "admin"
    db.commit()

    # The old customer token must no longer work.
    assert env.client.get("/v1/me", headers=customer_headers).status_code == 401

    # Issue a token reflecting the new admin role.
    admin_token = create_access_token(
        user.id, "admin", user.token_version
    )
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Demote the account back to customer.
    user.role = "user"
    db.commit()

    # The old admin token must no longer work either.
    assert env.client.get("/v1/me", headers=admin_headers).status_code == 401


def test_inactive_account_cannot_use_valid_token(env, db):
    from app.models import User

    headers = onboard(env, approve=False)
    user = db.query(User).filter_by(email="ada@example.com").one()

    user.is_active = False
    db.commit()

    response = env.client.get("/v1/me", headers=headers)
    assert response.status_code == 401


def test_invalid_jwt_signature_is_rejected(env):
    headers = onboard(env, approve=False)

    token = headers["Authorization"].removeprefix("Bearer ")
    parts = token.split(".")

    # Change the signature so it no longer matches the signed token.
    parts[2] = ("A" if parts[2][0] != "A" else "B") + parts[2][1:]
    tampered_token = ".".join(parts)

    response = env.client.get(
        "/v1/me",
        headers={"Authorization": f"Bearer {tampered_token}"},
    )
    assert response.status_code == 401


def test_expired_jwt_is_rejected(env, db, monkeypatch):
    from app.core.config import settings
    from app.core.security import create_access_token
    from app.models import User

    onboard(env, approve=False)
    user = db.query(User).filter_by(email="ada@example.com").one()

    # Issue a token whose expiration time is already in the past.
    monkeypatch.setattr(settings, "access_token_minutes", -1)
    expired_token = create_access_token(
        user.id, user.role, user.token_version
    )

    response = env.client.get(
        "/v1/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401

def test_wrong_current_password_does_not_change_password_or_revoke_token(env, db):
    from app.core.security import verify_password
    from app.models import User

    c = env.client
    old_headers = onboard(env, approve=False)
    user = db.query(User).filter_by(email="ada@example.com").one()

    original_hash = user.password_hash
    original_version = user.token_version

    response = c.post(
        "/v1/me/change-password",
        headers=old_headers,
        json={
            "current_password": "WrongPassword1",
            "new_password": "NewPassw0rd1",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "bad_credentials"

    db.refresh(user)
    assert user.password_hash == original_hash
    assert user.token_version == original_version
    assert verify_password("Passw0rdX", user.password_hash)

    # The original access token must remain valid.
    assert c.get("/v1/me", headers=old_headers).status_code == 200
