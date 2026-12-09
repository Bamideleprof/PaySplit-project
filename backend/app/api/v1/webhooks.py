import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import WebhookEvent
from app.providers import registry
from app.workers import queue

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/paystack")
async def paystack(request: Request, db: Session = Depends(get_db)):
    """Verify, record once, hand off to the job queue, answer fast. Duplicates are acknowledged and ignored."""
    provider = registry.get_payment_provider()
    raw = await request.body()
    if not provider.verify_webhook(raw, request.headers.get("x-paystack-signature", "")):
        raise HTTPException(401, "Invalid signature")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Invalid JSON")
    ev = provider.parse_webhook(payload)
    row = WebhookEvent(provider="paystack", event_id=ev.event_id, event_type=payload.get("event", ""), payload=payload)
    try:
        db.add(row)
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate"}
    if ev.kind != "ignored":
        queue.enqueue(db, "handle_webhook", {"event_row_id": row.id}, unique_key=f"webhook:{row.id}")
    else:
        row.processed = True
    db.commit()
    return {"status": "ok"}


@router.post("/didit")
async def didit(request: Request, db: Session = Depends(get_db)):
    provider = registry.get_hosted_provider()
    raw = await request.body()
    if not provider.verify_webhook(raw, request.headers):
        raise HTTPException(401, "Invalid signature")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Invalid JSON")
    res = provider.parse_webhook(payload)
    row = WebhookEvent(provider="didit", event_id=res.event_id, event_type=f"status.{res.status}", payload=payload)
    try:
        db.add(row)
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate"}
    queue.enqueue(db, "handle_webhook", {"event_row_id": row.id}, unique_key=f"webhook:{row.id}")
    db.commit()
    return {"status": "ok"}
