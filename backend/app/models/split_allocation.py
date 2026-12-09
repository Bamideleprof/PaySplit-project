from sqlalchemy import BigInteger, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SplitAllocation(Base):
    """Snapshot of one rule's outcome. Names are copied so history survives edits and deletions."""

    __tablename__ = "split_allocations"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("split_runs.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    rule_id: Mapped[int | None] = mapped_column(Integer)  # plain int on purpose: survives rule deletion
    rule_name: Mapped[str] = mapped_column(String(100))
    dest_type: Mapped[str] = mapped_column(String(12))
    dest_id: Mapped[int | None] = mapped_column(Integer)
    dest_label: Mapped[str] = mapped_column(String(150))
    priority: Mapped[int] = mapped_column(Integer)
    requested_amount: Mapped[int] = mapped_column(BigInteger)
    allocated_amount: Mapped[int] = mapped_column(BigInteger, default=0)
    available_before: Mapped[int] = mapped_column(BigInteger, default=0)
    status: Mapped[str] = mapped_column(String(15), default="pending")
    reason: Mapped[str | None] = mapped_column(String(255))
    transaction_id: Mapped[int | None] = mapped_column(Integer)

    run: Mapped["SplitRun"] = relationship(back_populates="allocations")  # noqa: F821
