from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, bad_request, conflict, not_found, unprocessable
from app.models import Beneficiary, Rule, User
from app.providers import registry
from app.providers.base import ProviderError, ProviderUnavailable

BENEFICIARY_CATEGORIES = ["Family", "Personal", "Rent", "Utilities", "Education", "Bills", "Food & Drinks", "Other"]


def get_owned(db: Session, user: User, bid: int) -> Beneficiary:
    b = db.get(Beneficiary, bid)
    if not b or b.user_id != user.id or b.removed:
        raise not_found("Beneficiary not found.")
    return b


def mask(account_number: str) -> str:
    return "*****" + account_number[-4:]


def resolve(account_number: str, bank_code: str) -> str:
    try:
        return registry.get_payment_provider().resolve_account(account_number, bank_code)
    except ProviderUnavailable:
        raise AppError(503, "Bank lookup is temporarily unavailable. Please try again.", "provider_unavailable")
    except ProviderError as exc:
        raise unprocessable(f"We couldn't verify that account: {exc}", "account_invalid")


def create(db: Session, user: User, bank_code: str, bank_name: str, account_number: str, category: str, narration: str | None) -> Beneficiary:
    if category not in BENEFICIARY_CATEGORIES:
        raise bad_request("Choose a valid category.")
    if db.scalar(select(Beneficiary.id).where(Beneficiary.user_id == user.id, Beneficiary.bank_code == bank_code,
                                              Beneficiary.account_number == account_number, Beneficiary.removed.is_(False))):
        raise conflict("You've already saved this account.", "duplicate")
    name = resolve(account_number, bank_code)  # always re-verified server side
    try:
        code = registry.get_payment_provider().create_transfer_recipient(name, account_number, bank_code)
    except ProviderUnavailable:
        raise AppError(503, "Could not save this account right now. Please try again.", "provider_unavailable")
    except ProviderError as exc:
        raise unprocessable(str(exc), "account_invalid")
    b = Beneficiary(user_id=user.id, name=name, category=category, bank_code=bank_code, bank_name=bank_name,
                    account_number=account_number, narration=narration, provider_recipient_code=code)
    db.add(b)
    db.flush()
    return b


def remove(db: Session, b: Beneficiary) -> None:
    if db.scalar(select(Rule.id).where(Rule.beneficiary_id == b.id)):
        raise conflict("Delete this beneficiary's split rule first.", "rule_exists")
    b.removed = True  # past transfers stay in history
