import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password cannot exceed 72 UTF-8 bytes.")
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        if len(password.encode("utf-8")) > 72:
            return False
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode())
    except (ValueError, TypeError, AttributeError):
        return False



def create_access_token(
    user_id: int,
    role: str,
    token_version: int = 0,
) -> str:
    exp = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_minutes
    )

    return jwt.encode(
        {
            "sub": str(user_id),
            "role": role,
            "ver": token_version,
            "exp": exp,
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_token(token: str) -> tuple[int, str, int] | None:
    try:
        data = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )

        return (
            int(data["sub"]),
            data.get("role", "user"),
            int(data.get("ver", 0)),
        )

    except (JWTError, KeyError, ValueError, TypeError):
        return None



def new_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str) -> str:
    return hmac.new(settings.jwt_secret.encode(), code.encode(), hashlib.sha256).hexdigest()
