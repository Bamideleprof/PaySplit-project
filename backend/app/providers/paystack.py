
import hashlib
import hmac
import json
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.providers.base import (
    ProviderError,
    ProviderNotFound,
    ProviderUnavailable,
    SalaryAccountInfo,
    TransferResult,
    WebhookEventData,
)


class PaystackProvider:
    name = "paystack"

    def _call(self, method: str, path: str, **kwargs) -> dict:
        if not settings.paystack_secret_key:
            raise ProviderError(
                "Paystack is not configured (set PAYSTACK_SECRET_KEY)."
            )

        try:
            with httpx.Client(
                base_url=settings.paystack_base_url,
                headers={
                    "Authorization": f"Bearer {settings.paystack_secret_key}"
                },
                timeout=20,
            ) as client:
                resp = client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise ProviderUnavailable(str(exc)) from exc

        try:
            body = resp.json()
        except ValueError:
            body = {}

        if resp.status_code == 404:
            message = body.get("message") or "Paystack resource not found"
            raise ProviderNotFound(message)

        if resp.status_code == 429:
            raise ProviderUnavailable("Paystack rate limit exceeded.")

        if resp.status_code >= 500:
            raise ProviderUnavailable(
                f"Paystack error {resp.status_code}"
            )

        if resp.status_code >= 400 or not body.get("status"):
            message = body.get("message") or (
                f"Paystack error {resp.status_code}"
            )

            # A duplicate transfer reference does not prove that the
            # original transfer failed. Its outcome must be verified.
            if (
                method.upper() == "POST"
                and path == "/transfer"
                and any(
                    phrase in message.lower()
                    for phrase in (
                        "duplicate",
                        "already exists",
                        "already been used",
                        "reference already",
                    )
                )
            ):
                raise ProviderUnavailable(
                    f"Transfer reference outcome uncertain: {message}"
                )

            raise ProviderError(message)

        return body

    def list_banks(self) -> list[dict]:
        body = self._call(
            "GET",
            "/bank",
            params={
                "country": "nigeria",
                "currency": "NGN",
                "perPage": 200,
            },
        )

        return sorted(
            (
                {"name": bank["name"], "code": bank["code"]}
                for bank in body["data"]
            ),
            key=lambda bank: bank["name"],
        )

    def resolve_account(
        self,
        account_number: str,
        bank_code: str,
    ) -> str:
        body = self._call(
            "GET",
            "/bank/resolve",
            params={
                "account_number": account_number,
                "bank_code": bank_code,
            },
        )

        return body["data"]["account_name"]

    def create_transfer_recipient(
        self,
        name: str,
        account_number: str,
        bank_code: str,
    ) -> str:
        body = self._call(
            "POST",
            "/transferrecipient",
            json={
                "type": "nuban",
                "name": name,
                "account_number": account_number,
                "bank_code": bank_code,
                "currency": "NGN",
            },
        )

        return body["data"]["recipient_code"]

    def get_customer(self, identifier: str) -> dict:
        """Fetch a Paystack customer by email or customer code."""
        return self._call(
            "GET",
            f"/customer/{quote(identifier, safe='')}",
        )["data"]

    def create_customer(
        self,
        email: str,
        first_name: str,
        last_name: str,
        phone: str | None,
    ) -> dict:
        """Create a Paystack customer."""
        return self._call(
            "POST",
            "/customer",
            json={
                "email": email,
                "first_name": first_name,
                "last_name": last_name,
                **({"phone": phone} if phone else {}),
            },
        )["data"]

    def get_or_create_customer(
        self,
        email: str,
        first_name: str,
        last_name: str,
        phone: str | None,
    ) -> dict:
        """Find an existing customer before attempting customer creation."""
        try:
            return self.get_customer(email)
        except ProviderNotFound:
            # If customer creation has an uncertain outcome, a later retry
            # starts with GET by email and can discover the created customer.
            return self.create_customer(
                email,
                first_name,
                last_name,
                phone,
            )

    @staticmethod
    def _salary_account_info(
        customer_code: str,
        dedicated_account: dict | None,
    ) -> SalaryAccountInfo:
        """Convert Paystack's dedicated-account response to our provider type."""
        account = dedicated_account or {}
        account_number = account.get("account_number")

        if (
            account_number
            and account.get("active", True)
            and account.get("assigned", True)
        ):
            return SalaryAccountInfo(
                customer_code,
                "active",
                account_number,
                account.get("account_name"),
                (account.get("bank") or {}).get("name"),
            )

        return SalaryAccountInfo(customer_code, "pending")

    def get_dedicated_account(
        self,
        customer_code: str,
    ) -> SalaryAccountInfo:
        """Reconcile account assignment by fetching the known Paystack customer."""
        customer = self.get_customer(customer_code)
        return self._salary_account_info(
            customer_code,
            customer.get("dedicated_account"),
        )

    def create_dedicated_account(
        self,
        customer_code: str,
    ) -> SalaryAccountInfo:
        """Request a dedicated account. A timeout must be treated as uncertain."""
        body = self._call(
            "POST",
            "/dedicated_account",
            json={
                "customer": customer_code,
                "preferred_bank": settings.paystack_preferred_bank,
            },
        )
        data = body.get("data") or {}

        return self._salary_account_info(customer_code, data)

    def create_salary_account(
        self,
        email,
        first_name,
        last_name,
        phone,
        id_type=None,
        id_number=None,
        user_id=None,
    ) -> SalaryAccountInfo:
        """Compatibility wrapper; new provisioning uses separate operations."""
        customer = self.get_or_create_customer(
            email,
            first_name,
            last_name,
            phone,
        )
        customer_code = customer["customer_code"]

        existing = self._salary_account_info(
            customer_code,
            customer.get("dedicated_account"),
        )
        if existing.status == "active":
            return existing

        if customer.get("dedicated_account"):
            return existing

        return self.create_dedicated_account(customer_code)

    def initiate_transfer(
        self,
        recipient_code,
        amount_kobo,
        reference,
        reason,
        destination_account_name=None,
    ) -> TransferResult:
        body = self._call(
            "POST",
            "/transfer",
            json={
                "source": "balance",
                "amount": amount_kobo,
                "recipient": recipient_code,
                "reference": reference,
                "reason": reason,
            },
        )

        status = (body.get("data") or {}).get("status", "pending")

        return TransferResult(
            "success" if status == "success" else "pending",
            reference,
        )

    def verify_transfer(self, reference: str) -> TransferResult:
        try:
            body = self._call(
                "GET",
                f"/transfer/verify/{reference}",
            )

        except ProviderError as exc:
            if isinstance(exc, ProviderNotFound) or (
                "not found" in str(exc).lower()
            ):
                return TransferResult("not_found")

            raise

        status = (body.get("data") or {}).get("status", "pending")

        if status == "success":
            return TransferResult("success", reference)

        if status in (
            "failed",
            "reversed",
            "abandoned",
            "rejected",
            "blocked",
        ):
            return TransferResult("failed", reference, status)

        return TransferResult("pending", reference)

    def verify_webhook(
        self,
        raw_body: bytes,
        signature: str,
    ) -> bool:
        if not settings.paystack_secret_key:
            return False

        expected = hmac.new(
            settings.paystack_secret_key.encode(),
            raw_body,
            hashlib.sha512,
        ).hexdigest()

        return hmac.compare_digest(expected, signature or "")

    def parse_webhook(self, payload: dict) -> WebhookEventData:
        event = payload.get("event", "")
        data = payload.get("data") or {}

        customer = data.get("customer") or {}

        identity = data.get("id")

        if identity is None or identity == "":
            identity = data.get("reference")

        if identity is not None and identity != "":
            event_id = f"{event}:{identity}"
        else:
            # Some Paystack events, especially assignment failures, may
            # not contain a transaction or event-specific resource ID.
            # Fingerprint the complete canonical payload instead of using
            # customer_code, which is shared by multiple events.
            canonical_payload = json.dumps(
                payload,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")

            fingerprint = hashlib.sha256(canonical_payload).hexdigest()
            event_id = f"{event}:{fingerprint}"

        if event == "charge.success" and data.get("channel") == "dedicated_nuban":
            auth = data.get("authorization") or {}
            account = (
                auth.get("receiver_bank_account_number")
                or (data.get("dedicated_account") or {}).get("account_number")
            )

            return WebhookEventData(
                "salary_credit",
                event_id,
                data.get("reference"),
                int(data.get("amount", 0)),
                account_number=account,
                customer_code=customer.get("customer_code"),
            )

        if event == "transfer.success":
            return WebhookEventData(
                "transfer_success",
                event_id,
                data.get("reference"),
                int(data.get("amount", 0)),
            )

        if event == "transfer.failed":
            return WebhookEventData(
                "transfer_failed",
                event_id,
                data.get("reference"),
                int(data.get("amount", 0)),
                reason=data.get("reason"),
            )

        if event == "transfer.reversed":
            return WebhookEventData(
                "transfer_reversed",
                event_id,
                data.get("reference"),
                int(data.get("amount", 0)),
            )

        if event == "dedicatedaccount.assign.success":
            account = data.get("dedicated_account") or {}

            return WebhookEventData(
                "account_assigned",
                event_id,
                customer_code=customer.get("customer_code"),
                account_number=account.get("account_number"),
                account_name=account.get("account_name"),
                bank_name=(account.get("bank") or {}).get("name"),
            )

        if event == "dedicatedaccount.assign.failed":
            return WebhookEventData(
                "account_failed",
                event_id,
                customer_code=customer.get("customer_code"),
            )

        return WebhookEventData("ignored", event_id)
