"""Creates the first admin. Run from backend/:  python ../scripts/seed_admin.py"""
import sys
sys.path.insert(0, ".")

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User

with SessionLocal() as db:
    if db.scalar(select(User).where(User.email == settings.admin_seed_email)):
        print("Admin already exists.")
    else:
        db.add(User(email=settings.admin_seed_email, first_name="Marcus", last_name="Vance", password_hash=hash_password(settings.admin_seed_password),
                    role="admin", email_verified=True, kyc_status="approved"))
        db.commit()
        print(f"Admin created: {settings.admin_seed_email}")
