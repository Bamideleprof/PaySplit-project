
from sqlalchemy.exc import IntegrityError

from app.api.v1.webhooks import _is_duplicate_webhook_event


def test_recognizes_duplicate_webhook_event():
    exc = IntegrityError(
        "INSERT",
        {},
        Exception(
            "UNIQUE constraint failed: "
            "webhook_events.provider, webhook_events.event_id"
        ),
    )

    assert _is_duplicate_webhook_event(exc) is True


def test_does_not_misclassify_other_integrity_errors():
    exc = IntegrityError(
        "INSERT",
        {},
        Exception("UNIQUE constraint failed: users.email"),
    )

    assert _is_duplicate_webhook_event(exc) is False


def test_does_not_misclassify_foreign_key_errors():
    exc = IntegrityError(
        "INSERT",
        {},
        Exception("FOREIGN KEY constraint failed"),
    )

    assert _is_duplicate_webhook_event(exc) is False
