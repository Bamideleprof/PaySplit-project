from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AdminPayin(Base):
    """An admin-initiated salary pay-in awaiting provider confirmation."""

    __tablename__ = "admin_payins"
    __table_args__ = (
        UniqueConstraint(
            "transaction_id",
            name="uq_admin_payins_transaction_id",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    admin_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )

    amount_kobo: Mapped[int] = mapped_column(BigInteger)

    # pending: awaiting a possible salary credit
    # review_required: one possible credit needs explicit admin verification
    # ambiguous: multiple requests could match the same credit
    # confirmed: an admin verified and linked the salary transaction
    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        server_default="pending",
        index=True,
    )

    transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transactions.id"),
        nullable=True,
    )

    # A webhook candidate is not proof that this admin request was fulfilled.
    candidate_provider_reference: Mapped[str | None] = mapped_column(
        String(60),
        index=True,
    )

    # Populated only after an admin verifies the candidate transaction.
    provider_reference: Mapped[str | None] = mapped_column(String(60), index=True)

    confirmed_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
