from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.auth import ChangePasswordIn
from app.schemas.user import ProfileUpdateIn, user_out
from app.services import audit_service, auth_service, kyc_service, salary_service

router = APIRouter(prefix="/me", tags=["profile"])


@router.get("")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_out(user, salary_service.get_account(db, user.id))


@router.patch("")
def update_me(body: ProfileUpdateIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.first_name:
        user.first_name = body.first_name.strip()
    if body.last_name:
        user.last_name = body.last_name.strip()
    if body.phone:
        user.phone = kyc_service.normalize_phone(user.country or "Nigeria", body.phone)
    if body.notification_prefs is not None:
        allowed = {"email", "push", "sms"}
        user.notification_prefs = {**(user.notification_prefs or {}), **{k: bool(v) for k, v in body.notification_prefs.items() if k in allowed}}
    db.commit()
    return user_out(user, salary_service.get_account(db, user.id))


@router.post("/change-password")
def change_password(body: ChangePasswordIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.change_password(db, user, body.current_password, body.new_password)
    audit_service.log(db, "auth.password_changed", user.id, "user", user.id, ip=client_ip(request))
    db.commit()
    return {"message": "Password updated."}
