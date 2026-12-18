"""Postgres-backed job queue. Claims use FOR UPDATE SKIP LOCKED so several workers never take the same job."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.models import Job


def _now() -> datetime:
    return datetime.now(timezone.utc)


def enqueue(db: Session, type_: str, payload: dict | None = None, unique_key: str | None = None, delay_seconds: int = 0) -> None:
    values = {
        "type": type_,
        "payload": payload or {},
        "unique_key": unique_key,
        "run_at": _now() + timedelta(seconds=delay_seconds),
    }

    dialect = db.get_bind().dialect.name

    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        raise NotImplementedError(
            f"Atomic job enqueue is not implemented for {dialect!r}"
        )

    statement = (
        insert(Job)
        .values(**values)
        .on_conflict_do_nothing(index_elements=[Job.unique_key])
    )
    db.execute(statement)


def claim_next(db: Session) -> Job | None:
    now = _now()
    stale = now - timedelta(minutes=10)

    stale_running = and_(
        Job.status == "running",
        or_(Job.locked_at.is_(None), Job.locked_at < stale),
    )

    exhausted = db.scalars(
        select(Job)
        .where(
            Job.attempts >= Job.max_attempts,
            or_(Job.status == "queued", stale_running),
        )
        .order_by(Job.run_at, Job.id)
        .limit(100)
        .with_for_update(skip_locked=True)
    ).all()

    for expired_job in exhausted:
        expired_job.status = "failed"
        expired_job.locked_at = None
        if not expired_job.last_error:
            expired_job.last_error = "Maximum attempts exhausted before job completion"

    if exhausted:
        db.commit()

    eligible_running = and_(
        Job.status == "running",
        Job.attempts < Job.max_attempts,
        or_(Job.locked_at.is_(None), Job.locked_at < stale),
    )

    job = db.scalar(
        select(Job)
        .where(
            or_(Job.status == "queued", eligible_running),
            Job.attempts < Job.max_attempts,
            Job.run_at <= now,
        )
        .order_by(Job.run_at, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )

    if not job:
        return None

    job.status = "running"
    job.locked_at = _now()
    job.attempts += 1
    db.commit()
    return job


def finish(db: Session, job: Job, error: str | None = None) -> None:
    job.locked_at = None

    if error is None:
        job.status = "done"
        job.last_error = None
    elif job.attempts >= job.max_attempts:
        job.status = "failed"
        job.last_error = error[:500]
    else:
        job.status = "queued"
        job.last_error = error[:500]
        job.run_at = _now() + timedelta(seconds=min(3600, 5 * 2 ** job.attempts))

    db.commit()
