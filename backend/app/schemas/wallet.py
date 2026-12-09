from pydantic import BaseModel, Field


class WalletIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str
    target_amount: float | None = Field(default=None, gt=0)  # naira, optional
    description: str | None = Field(default=None, max_length=255)
    accent_color: str = "green"


class MoveIn(BaseModel):
    amount: float = Field(gt=0)  # naira


def wallet_out(w, stats: dict, rule=None) -> dict:
    target = w.target_amount
    return {
        "id": w.id, "name": w.name, "category": w.category, "description": w.description, "accent_color": w.accent_color,
        "target_amount": target, "created_at": w.created_at, **stats,
        "progress_pct": min(100, round(stats["balance"] * 100 / target)) if target else None,
        "rule": {"id": rule.id, "method": rule.method, "value": rule.value, "status": rule.status, "created_at": rule.created_at} if rule else None,
    }
