from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import client_ip
from app.core.rate_limiter import rate_limit
from app.db.session import get_db
from app.schemas.auth import EmailIn, LoginIn, RegisterIn, ResetPasswordIn, TokenOut, VerifyEmailIn
from app.services import audit_service, auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=202, dependencies=[Depends(rate_limit("register", 10, 600))])
def register(body: RegisterIn, db: Session = Depends(get_db)):
    auth_service.register(db, body.first_name, body.last_name, body.email, body.password)
    db.commit()
    return {"message": "If this email can be registered, a verification code is on its way."}


@router.post("/verify-email", response_model=TokenOut, dependencies=[Depends(rate_limit("otp", 15, 600))])
def verify_email(body: VerifyEmailIn, db: Session = Depends(get_db)):
    token = auth_service.verify_email(db, body.email, body.code)
    db.commit()
    return TokenOut(access_token=token)


@router.post("/resend-code", status_code=202, dependencies=[Depends(rate_limit("resend", 6, 600))])
def resend(body: EmailIn, db: Session = Depends(get_db)):
    auth_service.resend(db, body.email)
    db.commit()
    return {"message": "If the account exists, a new code has been sent."}


@router.post("/login", response_model=TokenOut, dependencies=[Depends(rate_limit("login", 10, 300))])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    token = auth_service.login(db, body.email, body.password)
    audit_service.log(db, "auth.login", None, "user", body.email, ip=client_ip(request))
    db.commit()
    return TokenOut(access_token=token)


@router.post("/admin/login", response_model=TokenOut, dependencies=[Depends(rate_limit("admin_login", 8, 300))])
def admin_login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    token = auth_service.login(db, body.email, body.password, admin=True)
    audit_service.log(db, "admin.login", None, "user", body.email, ip=client_ip(request))
    db.commit()
    return TokenOut(access_token=token)


@router.post("/forgot-password", status_code=202, dependencies=[Depends(rate_limit("forgot", 6, 600))])
def forgot(body: EmailIn, db: Session = Depends(get_db)):
    auth_service.forgot_password(db, body.email)
    db.commit()
    return {"message": "If the account exists, a reset code has been sent."}


@router.post("/reset-password", dependencies=[Depends(rate_limit("reset", 10, 600))])
def reset(body: ResetPasswordIn, db: Session = Depends(get_db)):
    auth_service.reset_password(db, body.email, body.code, body.new_password)
    db.commit()
    return {"message": "Password updated. You can sign in now."}
