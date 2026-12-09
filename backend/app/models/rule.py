from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Rule(Base):
    """One rule per destination (unique wallet_id / beneficiary_id). value: kobo (fixed) or basis points (percent)."""

    __tablename__ = "rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    dest_type: Mapped[str] = mapped_column(String(12))  # wallet | beneficiary
    wallet_id: Mapped[int | None] = mapped_column(ForeignKey("wallets.id"), unique=True)
    beneficiary_id: Mapped[int | None] = mapped_column(ForeignKey("beneficiaries.id"), unique=True)
    method: Mapped[str] = mapped_column(String(10))  # fixed | percent
    value: Mapped[int] = mapped_column(BigInteger)
    priority: Mapped[int] = mapped_column(Integer, default=10)
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft | active | paused
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
