import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, bad_request, conflict, unprocessable
from app.domain import statuses as S
from app.models import KycRecord, User
from app.providers import registry
from app.providers.base import ProviderError, ProviderUnavailable
from app.services import audit_service, notification_service
from app.workers import queue


def get_record(db: Session, user: User) -> KycRecord:
    rec = db.scalar(select(KycRecord).where(KycRecord.user_id == user.id))
    if not rec:
        rec = KycRecord(user_id=user.id)
        db.add(rec)
        db.flush()
    return rec


def normalize_phone(country: str, phone: str) -> str:
    digits = re.sub(r"[\s\-()]", "", phone)
    if country.lower() == "nigeria":
        d = digits.removeprefix("+234").removeprefix("234").removeprefix("0")
        if not re.fullmatch(r"[789]\d{9}", d):
            raise unprocessable("Enter a valid Nigerian mobile number, e.g. 803 456 7890.")
        return f"+234{d}"
    if not re.fullmatch(r"\+?\d{7,15}", digits):
        raise unprocessable("Enter a valid phone number.")
    return digits if digits.startswith("+") else f"+{digits}"


def require_approved(user: User) -> None:
    from app.core.exceptions import kyc_required
    if user.kyc_status != S.KYC_APPROVED:
        raise kyc_required()


def set_profile(db: Session, user: User, country: str, phone: str) -> None:
    user.country = country.strip()
    user.phone = normalize_phone(country, phone)
    if user.kyc_status == S.KYC_NOT_STARTED:
        user.kyc_status = S.KYC_IN_PROGRESS
    get_record(db, user)


def _provider(user: User):
    try:
        return registry.get_verification_provider(user.country)
    except ProviderError as exc:
        raise bad_request(str(exc), "unsupported_country")


def submit_identity(db: Session, user: User, id_type: str, number: str) -> None:
    if not user.country or not user.phone:
        raise conflict("Complete your profile (country and phone) first.", "profile_incomplete")
    if user.kyc_status == S.KYC_APPROVED:
        raise conflict("Your identity is already verified.")
    if not re.fullmatch(r"\d{11}", number):
        raise unprocessable(f"A {id_type.upper()} is 11 digits.")
    rec = get_record(db, user)
    try:
        result = _provider(user).lookup_identity(id_type, number)
    except ProviderUnavailable:
        raise AppError(503, "Verification is temporarily unavailable. Please try again shortly.", "provider_unavailable")
    except ProviderError as exc:
        raise AppError(502, str(exc), "provider_error")
    rec.id_type, rec.id_last4 = id_type, number[-4:]
    if not result.found:
        rec.identity_status, user.kyc_status = "failed", S.KYC_ACTION_REQUIRED
        db.commit()
        raise unprocessable(f"We could not verify that {id_type.upper()}. Check the number and try again.", "identity_not_found")
    rec.identity_status, rec.provider_ref = "verified", result.provider_ref
    user.kyc_status = S.KYC_IN_PROGRESS
    audit_service.log(db, "kyc.identity_verified", user.id, "user", user.id, {"id_type": id_type, "last4": number[-4:]})


def _approve(db: Session, user: User) -> None:
    user.kyc_status = S.KYC_APPROVED
    notification_service.notify(db, user, "kyc_approved", "Identity approved",
                                "Your identity has been verified. Set up your salary partitions to get started.", mandatory=True)
    queue.enqueue(db, "provision_salary_account", {"user_id": user.id}, unique_key=f"provision:{user.id}")


def start_hosted_session(db: Session, user: User) -> str:
    """International path: send the user to the provider's hosted ID + liveness page. Result arrives by webhook."""
    from app.core.config import settings
    if not user.country or not user.phone:
        raise conflict("Complete your profile (country and phone) first.", "profile_incomplete")
    if user.kyc_status == S.KYC_APPROVED:
        raise conflict("Your identity is already verified.")
    if user.country.strip().lower() == "nigeria":
        raise bad_request("Nigerian users verify with a BVN or NIN.", "use_bvn_nin")
    try:
        session_id, url = registry.get_hosted_provider().start_session(str(user.id), f"{settings.frontend_url}/kyc?provider=hosted")
    except ProviderUnavailable:
        raise AppError(503, "Verification is temporarily unavailable. Please try again shortly.", "provider_unavailable")
    except ProviderError as exc:
        raise AppError(502, str(exc), "provider_error")
    rec = get_record(db, user)
    rec.provider, rec.provider_ref, rec.identity_status, rec.liveness_status = "didit", session_id, "in_progress", "in_progress"
    user.kyc_status = S.KYC_IN_PROGRESS
    audit_service.log(db, "kyc.hosted_started", user.id, "user", user.id, {"provider": "didit"})
    return url


def apply_hosted_result(db: Session, res) -> None:
    rec = db.scalar(select(KycRecord).where(KycRecord.provider == "didit", KycRecord.provider_ref == res.session_id))
    if not rec and res.vendor_ref.isdigit():
        rec = db.scalar(select(KycRecord).where(KycRecord.user_id == int(res.vendor_ref)))
    if not rec:
        raise ValueError(f"No KYC record for hosted session {res.session_id}")
    user = db.get(User, rec.user_id)
    if user.kyc_status == S.KYC_APPROVED:
        return  # a finalised approval never regresses
    if res.status == "approved":
        rec.identity_status = rec.liveness_status = "approved"
        _approve(db, user)
    elif res.status == "in_review":
        rec.identity_status = rec.liveness_status = "pending_review"
        user.kyc_status = S.KYC_PENDING_REVIEW
    elif res.status in ("declined", "abandoned"):
        rec.identity_status = rec.liveness_status = "failed"
        user.kyc_status = S.KYC_ACTION_REQUIRED
        notification_service.notify(db, user, "kyc_failed", "Verification needs attention",
                                    "We couldn't complete your identity verification. Please try again.", mandatory=True)
    audit_service.log(db, "kyc.hosted_result", user.id, "user", user.id, {"result": res.status})


def submit_liveness(db: Session, user: User, id_number: str, selfie_b64: str) -> str:
    rec = get_record(db, user)
    if rec.identity_status != "verified" or not rec.id_type:
        raise conflict("Verify your BVN or NIN first.", "identity_required")
    if id_number[-4:] != rec.id_last4:
        raise unprocessable("That ID number does not match the one you verified.")
    try:
        res = _provider(user).verify_liveness(rec.id_type, id_number, selfie_b64)
    except ProviderUnavailable:
        raise AppError(503, "Verification is temporarily unavailable. Please try again shortly.", "provider_unavailable")
    except ProviderError as exc:
        raise AppError(502, str(exc), "provider_error")
    rec.detail = {**(rec.detail or {}), **res.detail}
    if res.approved:
        rec.liveness_status = "approved"
        _approve(db, user)
    elif res.pending_review:
        rec.liveness_status, user.kyc_status = "pending_review", S.KYC_PENDING_REVIEW
    else:
        rec.liveness_status, user.kyc_status = "failed", S.KYC_ACTION_REQUIRED
        notification_service.notify(db, user, "kyc_failed", "Verification needs attention",
                                    res.reason or "We couldn't match your selfie. Please try again in good lighting.", mandatory=True)
    audit_service.log(db, "kyc.liveness", user.id, "user", user.id, {"result": user.kyc_status})
    return user.kyc_status
