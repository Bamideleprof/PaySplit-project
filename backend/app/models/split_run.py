from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SplitRun(Base):
    """An execution: what actually happened to one salary payment. Distinct from a Rule (the instruction)."""

    __tablename__ = "split_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    salary_transaction_id: Mapped[int] = mapped_column(Integer, unique=True)  # one run per salary payment
    trigger: Mapped[str] = mapped_column(String(10))  # auto | manual
    triggered_by: Mapped[int | None] = mapped_column(Integer)
    salary_amount: Mapped[int] = mapped_column(BigInteger)
    remaining_amount: Mapped[int] = mapped_column(BigInteger, default=0)
    status: Mapped[str] = mapped_column(String(25), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    allocations: Mapped[list["SplitAllocation"]] = relationship(back_populates="run", order_by="SplitAllocation.sequence")


from app.models.split_allocation import SplitAllocation  # noqa: E402
