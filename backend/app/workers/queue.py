"""Postgres-backed job queue. Claims use FOR UPDATE SKIP LOCKED so several workers never take the same job."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Job


def _now() -> datetime:
    return datetime.now(timezone.utc)


def enqueue(db: Session, type_: str, payload: dict | None = None, unique_key: str | None = None, delay_seconds: int = 0) -> None:
    if unique_key and db.scalar(select(Job.id).where(Job.unique_key == unique_key)):
        return  # already queued or done: duplicate prevention
    db.add(Job(type=type_, payload=payload or {}, unique_key=unique_key, run_at=_now() + timedelta(seconds=delay_seconds)))


def claim_next(db: Session) -> Job | None:
    stale = _now() - timedelta(minutes=10)
    job = db.scalar(
        select(Job)
        .where(or_(Job.status == "queued", (Job.status == "running") & (Job.locked_at < stale)), Job.run_at <= _now())
        .order_by(Job.run_at, Job.id).limit(1).with_for_update(skip_locked=True)
    )
    if not job:
        return None
    job.status, job.locked_at, job.attempts = "running", _now(), job.attempts + 1
    db.commit()
    return job


def finish(db: Session, job: Job, error: str | None = None) -> None:
    if error is None:
        job.status = "done"
    elif job.attempts >= job.max_attempts:
        job.status, job.last_error = "failed", error[:500]
    else:
        job.status, job.last_error = "queued", error[:500]
        job.run_at = _now() + timedelta(seconds=min(3600, 5 * 2 ** job.attempts))
    db.commit()
