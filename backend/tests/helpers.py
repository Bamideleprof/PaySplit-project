import hashlib
import hmac
import json
import re
import uuid


def otp_from(emails) -> str:
    return re.search(r"<b>(\d{6})</b>", emails[-1]["html"]).group(1)


def onboard(env, email="ada@example.com", approve=True) -> dict:
    """Register, verify email, finish KYC, return auth headers."""
    c = env.client
    assert c.post("/v1/auth/register", json={"first_name": "Ada", "last_name": "Obi", "email": email,
                                                "password": "Passw0rdX", "confirm_password": "Passw0rdX"}).status_code == 202
    env.drain()
    r = c.post("/v1/auth/verify-email", json={"email": email, "code": otp_from(env.emails)})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    if approve:
        assert c.post("/v1/kyc/profile", headers=h, json={"country": "Nigeria", "phone": "803 456 7890"}).status_code == 200
        assert c.post("/v1/kyc/identity", headers=h, json={"id_type": "bvn", "id_number": "22222222222"}).status_code == 200
        r = c.post("/v1/kyc/liveness", headers=h, json={"id_number": "22222222222", "selfie_image": "A" * 200})
        assert r.json()["status"] == "approved", r.text
        env.drain()  # provisions the salary account
    return h


def webhook(env, event: str, data: dict):
    """Post a Paystack webhook event with a valid test signature."""
    payload = {"event": event, "data": data}
    body = json.dumps(payload).encode()

    from app.core.config import settings
    sig = hmac.new(
        settings.paystack_secret_key.encode(),
        body,
        hashlib.sha512,
    ).hexdigest()

    return env.client.post(
        "/v1/webhooks/paystack",
        content=body,
        headers={"x-paystack-signature": sig},
    )



def pay_in(env, amount_kobo: int, reference: str | None = None, account="1029384756"):
    ref = reference or uuid.uuid4().hex[:10]
    r = webhook(env, "charge.success", {
        "id": ref,
        "reference": ref,
        "amount": amount_kobo,
        "status": "success",
        "currency": "NGN",
        "channel": "dedicated_nuban",
        "authorization": {
            "receiver_bank_account_number": account,
        },
        "customer": {"customer_code": "CUS_1"},
    })
    env.drain()
    return r
