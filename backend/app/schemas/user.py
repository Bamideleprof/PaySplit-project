from pydantic import BaseModel, Field

from app.models import User


class ProfileUpdateIn(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = None
    notification_prefs: dict | None = None


def user_out(u: User, salary_account=None) -> dict:
    return {
        "id": u.id, "email": u.email, "first_name": u.first_name, "last_name": u.last_name, "role": u.role,
        "email_verified": u.email_verified, "country": u.country, "phone": u.phone, "kyc_status": u.kyc_status,
        "employer": u.employer, "expected_salary": u.expected_salary, "payday": u.payday,
        "notification_prefs": u.notification_prefs or {}, "created_at": u.created_at,
        "tier": 2 if u.kyc_status == "approved" else 1,
        "salary_account": salary_account_out(salary_account) if salary_account else None,
    }


def salary_account_out(a) -> dict:
    return {"status": a.status, "account_number": a.account_number, "account_name": a.account_name, "bank_name": a.bank_name}
