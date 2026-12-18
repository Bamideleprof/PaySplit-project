"""Ports (Scope Appendix B). Core code depends on these, never on a vendor."""
from dataclasses import dataclass, field
from typing import Protocol


class ProviderError(Exception):
    """The provider answered and said no (definitive failure)."""

class ProviderNotFound(ProviderError):
    """The requested resource does not exist at the payment provider."""

class ProviderUnavailable(Exception):
    """Network failure or timeout. The outcome is UNKNOWN: reconcile before retrying."""


@dataclass
class SalaryAccountInfo:
    customer_code: str
    status: str  # active | pending
    account_number: str | None = None
    account_name: str | None = None
    bank_name: str | None = None


@dataclass
class TransferResult:
    status: str  # success | pending | failed | not_found
    provider_ref: str | None = None
    reason: str | None = None


@dataclass
class WebhookEventData:
    """Provider-independent event. kind: salary_credit | transfer_success | transfer_failed |
    transfer_reversed | ignored"""
    kind: str
    event_id: str
    reference: str | None = None
    amount: int = 0
    account_number: str | None = None
    customer_code: str | None = None
    account_name: str | None = None
    bank_name: str | None = None
    reason: str | None = None


@dataclass
class IdentityResult:
    found: bool
    first_name: str | None = None
    last_name: str | None = None
    provider_ref: str | None = None


@dataclass
class LivenessResult:
    approved: bool
    pending_review: bool = False
    confidence: float | None = None
    reason: str | None = None
    detail: dict = field(default_factory=dict)


@dataclass
class HostedResult:
    """Normalised outcome of a hosted (redirect-style) verification. status: approved | declined | in_review | abandoned | other"""
    session_id: str
    vendor_ref: str
    status: str
    event_id: str


class HostedVerificationProvider(Protocol):
    name: str
    def start_session(self, user_ref: str, callback_url: str) -> tuple[str, str]: ...  # (session_id, url to send the user to)
    def verify_webhook(self, raw_body: bytes, headers) -> bool: ...
    def parse_webhook(self, payload: dict) -> HostedResult: ...


class PaymentProvider(Protocol):
    name: str
    def list_banks(self) -> list[dict]: ...
    def resolve_account(self, account_number: str, bank_code: str) -> str: ...
    def create_transfer_recipient(self, name: str, account_number: str, bank_code: str) -> str: ...
    def get_customer(self, identifier: str) -> dict: ...
    def create_customer(self, email: str, first_name: str, last_name: str, phone: str | None) -> dict: ...
    def get_or_create_customer(self, email: str, first_name: str, last_name: str, phone: str | None) -> dict: ...
    def get_dedicated_account(self, customer_code: str) -> SalaryAccountInfo: ...
    def create_dedicated_account(self, customer_code: str) -> SalaryAccountInfo: ...
    def create_salary_account(self, email: str, first_name: str, last_name: str, phone: str | None, id_type: str | None = None, id_number: str | None = None, user_id: int | None = None) -> SalaryAccountInfo: ...
    def initiate_transfer(self, recipient_code: str, amount_kobo: int, reference: str, reason: str, destination_account_name: str | None = None) -> TransferResult: ...
    def verify_transfer(self, reference: str) -> TransferResult: ...
    def verify_webhook(self, raw_body: bytes, signature: str) -> bool: ...
    def parse_webhook(self, payload: dict) -> WebhookEventData: ...


class VerificationProvider(Protocol):
    name: str
    def lookup_identity(self, id_type: str, number: str) -> IdentityResult: ...
    def verify_liveness(self, id_type: str, number: str, selfie_b64: str) -> LivenessResult: ...
