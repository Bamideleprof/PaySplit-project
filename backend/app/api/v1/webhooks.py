import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import WebhookEvent
from app.providers import registry
from app.workers import queue

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _is_duplicate_webhook_event(exc: IntegrityError) -> bool:
    """Return True only for a duplicate provider/event ID."""
    constraint_name = "uq_webhook_events_provider_event_id"
    original = exc.orig

    # PostgreSQL (psycopg / psycopg2).
    diag = getattr(original, "diag", None)
    if getattr(diag, "constraint_name", None) == constraint_name:
        return True

    # SQLite.
    message = str(original).lower()
    if (
        "unique constraint failed:"
        " webhook_events.provider, webhook_events.event_id"
    ) in message:
        return True

    return False



def _minimize_paystack_payload(payload: dict, kind: str) -> dict:
    """Keep only the Paystack fields required for payment processing."""
    data = payload.get("data")
    data = data if isinstance(data, dict) else {}

    def scalar_fields(source, names):
        if not isinstance(source, dict):
            return {}
        return {
            key: source[key]
            for key in names
            if key in source
            and isinstance(source[key], (str, int, float))
            and not isinstance(source[key], bool)
        }

    safe_data = scalar_fields(data, ("id", "reference", "amount"))

    if kind == "salary_credit":
        safe_data.update(scalar_fields(
            data, ("channel", "status", "currency")
        ))
        customer = scalar_fields(
            data.get("customer"), ("customer_code",)
        )
        if customer:
            safe_data["customer"] = customer

        authorization = scalar_fields(
            data.get("authorization"),
            ("receiver_bank_account_number",),
        )
        if authorization:
            safe_data["authorization"] = authorization

        dedicated = scalar_fields(
            data.get("dedicated_account"), ("account_number",)
        )
        if dedicated:
            safe_data["dedicated_account"] = dedicated

    elif kind in {"transfer_failed"}:
        safe_data.update(scalar_fields(data, ("reason",)))

    elif kind == "account_assigned":
        customer = scalar_fields(
            data.get("customer"), ("customer_code",)
        )
        if customer:
            safe_data["customer"] = customer

        dedicated_source = data.get("dedicated_account")
        if not isinstance(dedicated_source, dict):
            dedicated_source = {}

        dedicated = scalar_fields(
            dedicated_source,
            ("account_number", "account_name"),
        )

        bank_source = dedicated_source.get("bank")
        if not isinstance(bank_source, dict):
            bank_source = {}

        bank = scalar_fields(bank_source, ("name",))
        if bank:
            dedicated["bank"] = bank
        if dedicated:
            safe_data["dedicated_account"] = dedicated

    elif kind == "account_failed":
        customer = scalar_fields(
            data.get("customer"), ("customer_code",)
        )
        if customer:
            safe_data["customer"] = customer

    return {
        "event": str(payload.get("event") or ""),
        "data": safe_data,
    }


@router.post("/paystack")
async def paystack(request: Request, db: Session = Depends(get_db)):
    """Accept verified Paystack events and queue payment processing."""
    provider = registry.get_payment_provider()
    raw = await request.body()
    signature = request.headers.get("x-paystack-signature", "")

    if not provider.verify_webhook(raw, signature):
        raise HTTPException(401, "Invalid Paystack signature")

    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid JSON")

    if not isinstance(payload, dict):
        raise HTTPException(400, "Invalid webhook payload")

    ev = provider.parse_webhook(payload)
    stored_payload = _minimize_paystack_payload(payload, ev.kind)

    row = WebhookEvent(
        provider="paystack",
        event_id=ev.event_id,
        event_type=str(payload.get("event") or ""),
        payload=stored_payload,
    )

    try:
        db.add(row)
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_webhook_event(exc):
            return {"status": "duplicate"}
        raise

    if ev.kind != "ignored":
        queue.enqueue(
            db,
            "handle_webhook",
            {"event_row_id": row.id},
            unique_key=f"webhook:{row.id}",
        )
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
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_webhook_event(exc):
            return {"status": "duplicate"}
        raise
    queue.enqueue(db, "handle_webhook", {"event_row_id": row.id}, unique_key=f"webhook:{row.id}")
    db.commit()
    return {"status": "ok"}
