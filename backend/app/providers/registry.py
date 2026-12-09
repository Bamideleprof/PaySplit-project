"""Region router: picks the adapter for a user's country. Tests can swap in fakes with set_*()."""
from app.providers.base import HostedVerificationProvider, PaymentProvider, ProviderError, VerificationProvider
from app.providers.didit import DiditProvider
from app.providers.dojah import DojahProvider
from app.providers.paystack import PaystackProvider

_payment: PaymentProvider | None = None
_verification: dict[str, VerificationProvider] = {}
_hosted: HostedVerificationProvider | None = None


def get_payment_provider() -> PaymentProvider:
    return _payment or PaystackProvider()


def get_verification_provider(country: str | None) -> VerificationProvider:
    if (country or "").strip().lower() == "nigeria":
        return _verification.get("nigeria") or DojahProvider()
    raise ProviderError("Use the hosted verification flow for this country.")


def set_payment_provider(p: PaymentProvider | None) -> None:
    global _payment
    _payment = p


def set_verification_provider(country: str, p: VerificationProvider | None) -> None:
    if p is None:
        _verification.pop(country, None)
    else:
        _verification[country] = p


def get_hosted_provider() -> HostedVerificationProvider:
    """International verification (hosted flow with ID document + liveness)."""
    return _hosted or DiditProvider()


def set_hosted_provider(p: HostedVerificationProvider | None) -> None:
    global _hosted
    _hosted = p
