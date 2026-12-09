"""Job loop. Run standalone (`python -m app.workers.runner`) or inside the API process (WORKER_IN_API=true)."""
import logging
import threading
import time

from app.db.session import SessionLocal
from app.workers import queue
from app.workers.tasks import HANDLERS, schedule_periodic

log = logging.getLogger("paysplit.worker")


def run_one(session_factory=SessionLocal) -> bool:
    with session_factory() as db:
        job = queue.claim_next(db)
        if not job:
            return False
        try:
            HANDLERS[job.type](db, job.payload)
            db.commit()
            queue.finish(db, job)
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            log.exception("job %s (%s) failed", job.id, job.type)
            job = db.get(type(job), job.id)
            queue.finish(db, job, error=str(exc) or exc.__class__.__name__)
        return True


def drain(limit: int = 200, session_factory=SessionLocal) -> int:
    n = 0
    while n < limit and run_one(session_factory):
        n += 1
    return n


def loop(stop: threading.Event, poll_seconds: float = 2.0) -> None:
    last_periodic = 0.0
    while not stop.is_set():
        try:
            if time.monotonic() - last_periodic > 300:
                schedule_periodic()
                last_periodic = time.monotonic()
            if not run_one():
                stop.wait(poll_seconds)
        except Exception:  # noqa: BLE001
            log.exception("worker loop error")
            stop.wait(poll_seconds)


if __name__ == "__main__":
    from app.core.logging import setup_logging
    setup_logging()
    loop(threading.Event())
