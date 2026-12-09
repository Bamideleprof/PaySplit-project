from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, forbidden
from app.core.security import decode_token
from app.db.session import get_db
from app.models import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    decoded = decode_token(creds.credentials) if creds else None
    user = db.get(User, decoded[0]) if decoded else None
    if not user or not user.is_active:
        raise AppError(401, "Please sign in to continue.", "unauthenticated")
    return user


def get_customer(user: User = Depends(get_current_user)) -> User:
    if user.role != "user":
        raise forbidden("This area is for customers.")
    return user


def get_current_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise forbidden("Admin access only.")  # customers can never reach admin routes
    return user


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None
