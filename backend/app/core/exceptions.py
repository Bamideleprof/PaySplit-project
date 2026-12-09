from fastapi import HTTPException


class AppError(HTTPException):
    def __init__(self, status: int, message: str, code: str = "error"):
        super().__init__(status_code=status, detail={"code": code, "message": message})


def bad_request(msg, code="bad_request"): return AppError(400, msg, code)
def forbidden(msg, code="forbidden"): return AppError(403, msg, code)
def not_found(msg="Not found."): return AppError(404, msg, "not_found")
def conflict(msg, code="conflict"): return AppError(409, msg, code)
def unprocessable(msg, code="invalid"): return AppError(422, msg, code)
def kyc_required(): return AppError(403, "Complete identity verification to use this feature.", "kyc_required")
