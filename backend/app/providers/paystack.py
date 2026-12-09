import hashlib
import hmac

import httpx

from app.core.config import settings
from app.providers.base import (
    ProviderError, ProviderUnavailable, SalaryAccountInfo, TransferResult, WebhookEventData,
)


class PaystackProvider:
    name = "paystack"

    def _call(self, method: str, path: str, **kwargs) -> dict:
        if not settings.paystack_secret_key:
            raise ProviderError("Paystack is not configured (set PAYSTACK_SECRET_KEY).")
        try:
            with httpx.Client(
                base_url=settings.paystack_base_url,
                headers={"Authorization": f"Bearer {settings.paystack_secret_key}"},
                timeout=20,
            ) as client:
                resp = client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(str(exc)) from exc
        try:
            body = resp.json()
        except ValueError:
            body = {}
        if resp.status_code >= 500:
            raise ProviderUnavailable(f"Paystack error {resp.status_code}")
        if resp.status_code >= 400 or not body.get("status"):
            raise ProviderError(body.get("message") or f"Paystack error {resp.status_code}")
        return body

    def list_banks(self) -> list[dict]:
        body = self._call("GET", "/bank", params={"country": "nigeria", "currency": "NGN", "perPage": 200})
        return sorted(({"name": b["name"], "code": b["code"]} for b in body["data"]), key=lambda b: b["name"])

    def resolve_account(self, account_number: str, bank_code: str) -> str:
        body = self._call("GET", "/bank/resolve", params={"account_number": account_number, "bank_code": bank_code})
        return body["data"]["account_name"]

    def create_transfer_recipient(self, name: str, account_number: str, bank_code: str) -> str:
        body = self._call("POST", "/transferrecipient", json={
            "type": "nuban", "name": name, "account_number": account_number, "bank_code": bank_code, "currency": "NGN",
        })
        return body["data"]["recipient_code"]

    def create_salary_account(self, email, first_name, last_name, phone) -> SalaryAccountInfo:
        cust = self._call("POST", "/customer", json={
            "email": email, "first_name": first_name, "last_name": last_name, **({"phone": phone} if phone else {}),
        })["data"]
        code = cust["customer_code"]
        body = self._call("POST", "/dedicated_account", json={
            "customer": code, "preferred_bank": settings.paystack_preferred_bank,
        })
        data = body.get("data") or {}
        if data.get("account_number"):
            return SalaryAccountInfo(code, "active", data["account_number"], data.get("account_name"), (data.get("bank") or {}).get("name"))
        return SalaryAccountInfo(code, "pending")  # "Assign dedicated account in progress": webhook completes it

    def initiate_transfer(self, recipient_code, amount_kobo, reference, reason) -> TransferResult:
        body = self._call("POST", "/transfer", json={
            "source": "balance", "amount": amount_kobo, "recipient": recipient_code, "reference": reference, "reason": reason,
        })
        status = (body.get("data") or {}).get("status", "pending")
        return TransferResult("success" if status == "success" else "pending", reference)

    def verify_transfer(self, reference: str) -> TransferResult:
        try:
            body = self._call("GET", f"/transfer/verify/{reference}")
        except ProviderError as exc:
            if "not found" in str(exc).lower():
                return TransferResult("not_found")
            raise
        status = (body.get("data") or {}).get("status", "pending")
        if status == "success":
            return TransferResult("success", reference)
        if status in ("failed", "reversed", "abandoned", "rejected", "blocked"):
            return TransferResult("failed", reference, status)
        return TransferResult("pending", reference)

    def verify_webhook(self, raw_body: bytes, signature: str) -> bool:
        if not settings.paystack_secret_key:
            return False
        expected = hmac.new(settings.paystack_secret_key.encode(), raw_body, hashlib.sha512).hexdigest()
        return hmac.compare_digest(expected, signature or "")

    def parse_webhook(self, payload: dict) -> WebhookEventData:
        event, data = payload.get("event", ""), payload.get("data") or {}
        event_id = f"{event}:{data.get('id') or data.get('reference') or (data.get('customer') or {}).get('customer_code')}"
        if event == "charge.success" and data.get("channel") == "dedicated_nuban":
            auth = data.get("authorization") or {}
            account = auth.get("receiver_bank_account_number") or (data.get("dedicated_account") or {}).get("account_number")
            return WebhookEventData("salary_credit", event_id, data.get("reference"), int(data.get("amount", 0)), account_number=account,
                                    customer_code=(data.get("customer") or {}).get("customer_code"))
        if event == "transfer.success":
            return WebhookEventData("transfer_success", event_id, data.get("reference"), int(data.get("amount", 0)))
        if event == "transfer.failed":
            return WebhookEventData("transfer_failed", event_id, data.get("reference"), int(data.get("amount", 0)), reason=data.get("reason"))
        if event == "transfer.reversed":
            return WebhookEventData("transfer_reversed", event_id, data.get("reference"), int(data.get("amount", 0)))
        if event == "dedicatedaccount.assign.success":
            acct = data.get("dedicated_account") or {}
            return WebhookEventData("account_assigned", event_id, customer_code=(data.get("customer") or {}).get("customer_code"),
                                    account_number=acct.get("account_number"), account_name=acct.get("account_name"),
                                    bank_name=(acct.get("bank") or {}).get("name"))
        if event == "dedicatedaccount.assign.failed":
            return WebhookEventData("account_failed", event_id, customer_code=(data.get("customer") or {}).get("customer_code"))
        return WebhookEventData("ignored", event_id)
