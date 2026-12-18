from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class KycRecord(Base):
    """Never stores a full BVN/NIN: only the last 4 digits and the provider's reference."""

    __tablename__ = "kyc_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    provider: Mapped[str] = mapped_column(String(30), default="dojah")
    id_type: Mapped[str | None] = mapped_column(String(10))  # bvn | nin
    id_last4: Mapped[str | None] = mapped_column(String(4))
    id_fingerprint: Mapped[str | None] = mapped_column(String(64))  # keyed HMAC; never the raw BVN/NIN
    identity_status: Mapped[str] = mapped_column(String(30), default="not_started")
    liveness_status: Mapped[str] = mapped_column(String(30), default="not_started")
    provider_ref: Mapped[str | None] = mapped_column(String(100))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
