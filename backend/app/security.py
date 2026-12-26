import hmac, os
from fastapi import Header, HTTPException

def _check(provided: str | None, expected: str | None, label: str):
    if not expected or len(expected) < 32:
        raise HTTPException(status_code=503, detail=f"{label} authentication is not securely configured; use a random token of at least 32 characters")
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")

def require_admin(authorization: str | None = Header(default=None)):
    token = authorization.removeprefix("Bearer ").strip() if authorization else None
    _check(token, os.getenv("JUICED_ADMIN_TOKEN"), "Admin")

def require_device(authorization: str | None = Header(default=None)):
    token = authorization.removeprefix("Bearer ").strip() if authorization else None
    _check(token, os.getenv("JUICED_DEVICE_TOKEN"), "Device")
