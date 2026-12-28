import hashlib, hmac, os
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import get_db
from .models import DeviceCredential, Machine, utcnow

def _check(provided: str | None, expected: str | None, label: str):
    if not expected or len(expected) < 32:
        raise HTTPException(status_code=503, detail=f"{label} authentication is not securely configured; use a random token of at least 32 characters")
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Unauthorized")

def require_admin(authorization: str | None = Header(default=None)):
    token = authorization.removeprefix("Bearer ").strip() if authorization else None
    _check(token, os.getenv("JUICED_ADMIN_TOKEN"), "Admin")

def require_device(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Machine | None:
    token = authorization.removeprefix("Bearer ").strip() if authorization and authorization.startswith("Bearer ") else None
    if not token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    credential = db.scalar(select(DeviceCredential).where(
        DeviceCredential.token_hash == digest,
        DeviceCredential.revoked_at.is_(None),
    ))
    if credential and hmac.compare_digest(credential.token_hash, digest):
        now = utcnow()
        if credential.expires_at is not None and credential.expires_at <= now:
            raise HTTPException(status_code=401, detail="Unauthorized")
        machine = db.get(Machine, credential.machine_id)
        if not machine or not machine.station_did:
            raise HTTPException(status_code=403, detail="Device is not assigned to a registered station")
        credential.last_used_at = now
        db.commit()
        return machine

    # Temporary compatibility is opt-in and disabled by default. It grants no
    # station identity and must not be enabled in a production deployment.
    if os.getenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "false").lower() == "true":
        expected = os.getenv("JUICED_DEVICE_TOKEN")
        if expected and len(expected) >= 32 and hmac.compare_digest(token, expected):
            return None
    raise HTTPException(status_code=401, detail="Unauthorized")


def require_station_device(device: Machine | None = Depends(require_device)) -> Machine:
    """Require a credential bound to a registered station for station APIs."""
    if device is None:
        raise HTTPException(401, detail="A station-specific device credential is required")
    return device
