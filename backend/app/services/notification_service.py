from html import escape

from sqlalchemy.orm import Session

from app.models import Notification, User
from app.workers import queue


def notify(
    db: Session,
    user: User,
    kind: str,
    title: str,
    body: str,
    email: bool = True,
    mandatory: bool = False,
    dedupe_key: str | None = None,
) -> None:
    """Create an in-app notification and queue its optional email.

    The notification row is the durable identity for its email job. This
    prevents duplicate queue entries for the same notification. Callers
    should supply a stable dedupe_key for repeatable business events.
    """
    if dedupe_key is None:
        notification = Notification(
            user_id=user.id,
            kind=kind,
            title=title[:150],
            body=body[:500],
        )
        db.add(notification)
        db.flush()
        notification_id = notification.id
    else:
        dialect = db.get_bind().dialect.name

        if dialect == "postgresql":
            from sqlalchemy.dialects.postgresql import insert
        elif dialect == "sqlite":
            from sqlalchemy.dialects.sqlite import insert
        else:
            raise NotImplementedError(
                f"Notification deduplication is not supported for {dialect}."
            )

        statement = (
            insert(Notification)
            .values(
                user_id=user.id,
                dedupe_key=dedupe_key,
                kind=kind,
                title=title[:150],
                body=body[:500],
            )
            .on_conflict_do_nothing(index_elements=[Notification.dedupe_key])
            .returning(Notification.id)
        )

        notification_id = db.execute(statement).scalar_one_or_none()
        if notification_id is None:
            return

    prefs = user.notification_prefs or {}
    if email and (mandatory or prefs.get("email", True)):
        safe_name = escape(user.first_name or "there")
        safe_body = escape(body[:500]).replace("\\n", "<br>")
        queue.enqueue(
            db,
            "send_email",
            {
                "to": user.email,
                "subject": title[:150],
                "html": f"<p>Hi {safe_name},</p><p>{safe_body}</p>",
            },
            unique_key=f"notification-email:{notification_id}",
        )
