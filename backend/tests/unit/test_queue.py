from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.models.job import Job
from app.workers import queue


def make_session():
    engine = create_engine("sqlite:///:memory:")
    Job.__table__.create(engine)
    return engine, Session(engine)


def count_jobs(db):
    return db.scalar(select(func.count()).select_from(Job))


def test_enqueue_ignores_duplicate_unique_key():
    engine, db = make_session()
    try:
        queue.enqueue(db, "reconcile", {}, unique_key="reconcile:test")
        db.commit()

        queue.enqueue(db, "reconcile", {}, unique_key="reconcile:test")
        db.commit()

        assert count_jobs(db) == 1
    finally:
        db.close()
        engine.dispose()


def test_enqueue_accepts_distinct_unique_keys():
    engine, db = make_session()
    try:
        queue.enqueue(db, "reconcile", {}, unique_key="reconcile:first")
        queue.enqueue(db, "reconcile", {}, unique_key="reconcile:second")
        db.commit()

        assert count_jobs(db) == 2
    finally:
        db.close()
        engine.dispose()


def test_enqueue_accepts_multiple_jobs_without_unique_keys():
    engine, db = make_session()
    try:
        queue.enqueue(db, "send_email", {"recipient": "one@example.com"})
        queue.enqueue(db, "send_email", {"recipient": "two@example.com"})
        db.commit()

        assert count_jobs(db) == 2
    finally:
        db.close()
        engine.dispose()


def test_claim_queued_job_increments_attempts_and_sets_lock():
    from datetime import datetime, timezone

    engine, db = make_session()
    try:
        job = Job(
            type="reconcile",
            payload={},
            status="queued",
            attempts=0,
            max_attempts=6,
            run_at=datetime.now(timezone.utc),
        )
        db.add(job)
        db.commit()

        claimed = queue.claim_next(db)

        assert claimed is not None
        assert claimed.id == job.id
        assert claimed.status == "running"
        assert claimed.attempts == 1
        assert claimed.locked_at is not None
    finally:
        db.close()
        engine.dispose()


def test_claim_reclaims_stale_running_job():
    from datetime import datetime, timedelta, timezone

    engine, db = make_session()
    try:
        job = Job(
            type="reconcile",
            payload={},
            status="running",
            attempts=2,
            max_attempts=6,
            run_at=datetime.now(timezone.utc) - timedelta(hours=1),
            locked_at=datetime.now(timezone.utc) - timedelta(minutes=11),
        )
        db.add(job)
        db.commit()

        claimed = queue.claim_next(db)

        assert claimed is not None
        assert claimed.id == job.id
        assert claimed.status == "running"
        assert claimed.attempts == 3
        assert claimed.locked_at is not None
    finally:
        db.close()
        engine.dispose()


def test_claim_reclaims_running_job_with_null_lock():
    from datetime import datetime, timezone

    engine, db = make_session()
    try:
        job = Job(
            type="reconcile",
            payload={},
            status="running",
            attempts=1,
            max_attempts=6,
            run_at=datetime.now(timezone.utc),
            locked_at=None,
        )
        db.add(job)
        db.commit()

        claimed = queue.claim_next(db)

        assert claimed is not None
        assert claimed.id == job.id
        assert claimed.attempts == 2
        assert claimed.locked_at is not None
    finally:
        db.close()
        engine.dispose()


def test_claim_marks_exhausted_stale_job_failed():
    from datetime import datetime, timedelta, timezone

    engine, db = make_session()
    try:
        job = Job(
            type="reconcile",
            payload={},
            status="running",
            attempts=6,
            max_attempts=6,
            run_at=datetime.now(timezone.utc) - timedelta(hours=1),
            locked_at=datetime.now(timezone.utc) - timedelta(minutes=11),
        )
        db.add(job)
        db.commit()

        claimed = queue.claim_next(db)
        db.refresh(job)

        assert claimed is None
        assert job.status == "failed"
        assert job.attempts == 6
        assert job.locked_at is None
        assert job.last_error
    finally:
        db.close()
        engine.dispose()


def test_finish_clears_lock_when_job_completes():
    from datetime import datetime, timezone

    engine, db = make_session()
    try:
        job = Job(
            type="reconcile",
            payload={},
            status="running",
            attempts=1,
            max_attempts=6,
            run_at=datetime.now(timezone.utc),
            locked_at=datetime.now(timezone.utc),
        )
        db.add(job)
        db.commit()

        queue.finish(db, job)
        db.refresh(job)

        assert job.status == "done"
        assert job.locked_at is None
    finally:
        db.close()
        engine.dispose()
