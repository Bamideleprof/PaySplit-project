"""Creates the first admin. Run from backend/: python scripts/seed_admin.py"""

import sys

sys.path.insert(0, ".")

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User


email = settings.admin_seed_email.strip().lower()
password = settings.admin_seed_password

if not email or not password:
    raise SystemExit(
        "Admin credentials are missing. Set ADMIN_SEED_EMAIL "
        "and ADMIN_SEED_PASSWORD before running this script."
    )

if len(password.encode("utf-8")) > 72:
    raise SystemExit("Admin password cannot exceed 72 UTF-8 bytes.")

if (
    len(password) < 8
    or not any(c.islower() for c in password)
    or not any(c.isupper() for c in password)
    or not any(c.isdigit() for c in password)
):
    raise SystemExit(
        "Admin password must be 8+ characters and contain "
        "uppercase, lowercase and numeric characters."
    )

with SessionLocal() as db:
    existing = db.scalar(
        select(User).where(User.email == email)
    )

    if existing:
        print("Admin already exists.")
    else:
        db.add(
            User(
                email=email,
                first_name="PaySplit",
                last_name="Administrator",
                password_hash=hash_password(password),
                role="admin",
                email_verified=True,
                kyc_status="approved",
            )
        )
        db.commit()
        print(f"Admin created: {email}")
