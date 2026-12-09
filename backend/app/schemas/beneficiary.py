from pydantic import BaseModel, Field


class ResolveIn(BaseModel):
    account_number: str = Field(pattern=r"^\d{10}$")
    bank_code: str


class BeneficiaryIn(BaseModel):
    bank_code: str
    bank_name: str
    account_number: str = Field(pattern=r"^\d{10}$")
    category: str
    narration: str | None = Field(default=None, max_length=255)


def beneficiary_out(b, rule=None, reveal: bool = False) -> dict:
    return {
        "id": b.id, "name": b.name, "category": b.category, "bank_name": b.bank_name, "narration": b.narration,
        "account_number": b.account_number if reveal else "*****" + b.account_number[-4:], "created_at": b.created_at,
        "rule": {"id": rule.id, "method": rule.method, "value": rule.value, "status": rule.status, "created_at": rule.created_at} if rule else None,
    }
