from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LedgerAccount(Base):
    __tablename__ = "ledger_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(60), unique=True)  # e.g. USER:3:SALARY, USER:3:WALLET:7, SYSTEM:PROVIDER_POOL
    kind: Mapped[str] = mapped_column(String(20))  # salary | wallet | system
    user_id: Mapped[int | None] = mapped_column(Integer, index=True)
    wallet_id: Mapped[int | None] = mapped_column(Integer)


class LedgerEntry(Base):
    """Immutable. Never update or delete. Corrections are new journals."""

    __tablename__ = "ledger_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("ledger_accounts.id"), index=True)
    direction: Mapped[str] = mapped_column(String(6))
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
