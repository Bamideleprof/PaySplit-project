import hmac
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError, bad_request, unprocessable
from app.core.security import create_access_token, hash_otp, hash_password, new_otp, verify_password
from app.models import OtpCode, User
from app.workers import queue

PASSWORD_RE = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,128}$")


def check_password_strength(pw: str) -> None:
    if len(pw.encode("utf-8")) > 72:
        raise unprocessable("Password cannot exceed 72 UTF-8 bytes.")

    if not PASSWORD_RE.match(pw):
        raise unprocessable(
            "Password must be 8+ characters with an uppercase letter, "
            "a lowercase letter and a number."
        )


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)



def issue_otp(db: Session, user: User, purpose: str) -> None:
    last = db.scalar(
        select(OtpCode)
        .where(
            OtpCode.user_id == user.id,
            OtpCode.purpose == purpose,
        )
        .order_by(OtpCode.id.desc())
        .limit(1)
    )

    if last and _now() - _aware(last.created_at) < timedelta(seconds=60):
        raise AppError(
            429,
            "Please wait a few seconds before requesting another code.",
            "rate_limited",
        )

    # Invalidate every previously issued, unused OTP for this purpose.
    previous_codes = db.scalars(
        select(OtpCode).where(
            OtpCode.user_id == user.id,
            OtpCode.purpose == purpose,
            OtpCode.used.is_(False),
        )
    ).all()

    for previous_code in previous_codes:
        previous_code.used = True

    code = new_otp()

    otp = OtpCode(
        user_id=user.id,
        purpose=purpose,
        code_hash=hash_otp(code),
        expires_at=_now() + timedelta(minutes=settings.otp_ttl_minutes),
    )
    db.add(otp)
    db.flush()

    subject = {
        "email_verify": "Verify your PaySplit email",
        "password_reset": "Reset your PaySplit password",
    }.get(purpose, "Your PaySplit security code")

    queue.enqueue(
        db,
        "send_email",
        {
            "to": user.email,
            "subject": subject,
            "html": (
                f"<p>Your PaySplit code is <b>{code}</b>. "
                f"It expires in {settings.otp_ttl_minutes} minutes.</p>"
            ),
        },
        unique_key=f"otp-email:{otp.id}",
    )


def check_otp(db: Session, user: User, purpose: str, code: str) -> None:
    otp = db.scalar(select(OtpCode).where(OtpCode.user_id == user.id, OtpCode.purpose == purpose, OtpCode.used.is_(False))
                    .order_by(OtpCode.id.desc()).limit(1))
    if not otp or _aware(otp.expires_at) < _now():
        raise bad_request("That code is invalid or has expired. Request a new one.", "invalid_code")
    if otp.attempts >= settings.otp_max_attempts:
        raise AppError(429, "Too many wrong attempts. Request a new code.", "too_many_attempts")
    otp.attempts += 1
    if not hmac.compare_digest(
        otp.code_hash,
        hash_otp(code.strip()),
    ):
        db.commit()
        raise bad_request("That code is incorrect.", "invalid_code")
    otp.used = True


def register(db: Session, first_name: str, last_name: str, email: str, password: str) -> None:
    """Same response whether or not the email exists, so accounts can't be enumerated."""
    check_password_strength(password)
    email = email.lower().strip()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        if not existing.email_verified:
            try:
                issue_otp(db, existing, "email_verify")
            except AppError:
                pass
        return
    user = User(email=email, first_name=first_name.strip(), last_name=last_name.strip(), password_hash=hash_password(password),
                notification_prefs={"email": True, "push": True, "sms": False})
    db.add(user)
    db.flush()
    issue_otp(db, user, "email_verify")


def verify_email(db: Session, email: str, code: str) -> str:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user:
        raise bad_request("That code is invalid or has expired. Request a new one.", "invalid_code")
    check_otp(db, user, "email_verify", code)
    user.email_verified = True
    return create_access_token(user.id, user.role, user.token_version)


def resend(db: Session, email: str) -> None:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user and not user.email_verified:
        issue_otp(db, user, "email_verify")


def login(db: Session, email: str, password: str, admin: bool = False) -> str:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user or not user.is_active or not verify_password(password, user.password_hash) or (admin and user.role != "admin") or (not admin and user.role == "admin"):
        raise AppError(401, "Email or password is incorrect.", "bad_credentials")
    if not user.email_verified:
        raise AppError(403, "Verify your email to continue.", "email_not_verified")
    return create_access_token(user.id, user.role, user.token_version)


def forgot_password(db: Session, email: str) -> None:
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if user and user.is_active:
        try:
            issue_otp(db, user, "password_reset")
        except AppError:
            pass


def reset_password(db: Session, email: str, code: str, new_password: str) -> None:
    check_password_strength(new_password)
    user = db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user or not user.is_active:
        raise bad_request("That code is invalid or has expired.", "invalid_code")
    check_otp(db, user, "password_reset", code)
    user.password_hash = hash_password(new_password)
    user.token_version += 1


def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not verify_password(current, user.password_hash):
        raise bad_request("Current password is incorrect.", "bad_credentials")
    check_password_strength(new)
    user.password_hash = hash_password(new)
    user.token_version += 1
