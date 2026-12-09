from sqlalchemy.orm import Session

from app.models import Notification, User
from app.workers import queue


def notify(db: Session, user: User, kind: str, title: str, body: str, email: bool = True, mandatory: bool = False) -> None:
    """In-app notification plus (optionally) email. Security/compliance notices are mandatory."""
    db.add(Notification(user_id=user.id, kind=kind, title=title, body=body[:500]))
    prefs = user.notification_prefs or {}
    if email and (mandatory or prefs.get("email", True)):
        queue.enqueue(db, "send_email", {"to": user.email, "subject": title, "html": f"<p>Hi {user.first_name},</p><p>{body}</p>"})
