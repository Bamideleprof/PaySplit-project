from sqlalchemy.orm import Session

from app.models import AuditLog


def log(db: Session, action: str, actor_id: int | None = None, target_type: str | None = None,
        target_id=None, meta: dict | None = None, ip: str | None = None) -> None:
    """Never put secrets, BVN/NIN or full account numbers in `meta`."""
    db.add(AuditLog(actor_id=actor_id, action=action, target_type=target_type,
                    target_id=str(target_id) if target_id is not None else None, meta=meta or {}, ip=ip))
