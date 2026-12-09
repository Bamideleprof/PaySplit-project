from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.domain.money import naira_to_kobo, percent_to_bp


class RuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    dest_type: Literal["wallet", "beneficiary"]
    wallet_id: int | None = None
    beneficiary_id: int | None = None
    method: Literal["fixed", "percent"]
    value: float = Field(gt=0)  # naira for fixed, percent (0-100) for percent
    priority: int = Field(default=10, ge=1, le=10)
    status: Literal["draft", "active", "paused"] = "draft"

    @model_validator(mode="after")
    def one_destination(self):
        if self.dest_type == "wallet" and not self.wallet_id:
            raise ValueError("Select a wallet")
        if self.dest_type == "beneficiary" and not self.beneficiary_id:
            raise ValueError("Select a beneficiary")
        return self

    def to_service(self) -> dict:
        try:
            value = naira_to_kobo(self.value) if self.method == "fixed" else percent_to_bp(self.value)
        except ValueError as exc:
            raise ValueError(str(exc))
        return {"name": self.name.strip(), "dest_type": self.dest_type,
                "wallet_id": self.wallet_id if self.dest_type == "wallet" else None,
                "beneficiary_id": self.beneficiary_id if self.dest_type == "beneficiary" else None,
                "method": self.method, "value": value, "priority": self.priority, "status": self.status}


class RuleStatusIn(BaseModel):
    status: Literal["draft", "active", "paused"]


def rule_out(r, dest_label: str, allocated_this_month: int = 0) -> dict:
    return {"id": r.id, "name": r.name, "dest_type": r.dest_type, "wallet_id": r.wallet_id, "beneficiary_id": r.beneficiary_id,
            "destination": dest_label, "method": r.method, "value": r.value, "priority": r.priority, "status": r.status,
            "created_at": r.created_at, "allocated_this_month": allocated_this_month}
