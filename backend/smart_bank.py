"""JUICED smart-bank authorization reference model.

This is a software policy model for future bank firmware, NOT a USB power
switch driver. Hardware output remains disabled until a verified controller
and independent electrical safety tests exist.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib, hmac, json

@dataclass(frozen=True)
class OutputDecision:
    enabled: bool
    reason: str


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def issue_grant(secret: bytes, bank_id: str, rental_id: str, expires_at: str) -> dict:
    if not secret or len(secret) < 32:
        raise ValueError("A 256-bit or stronger per-bank signing key is required")
    if not bank_id or not rental_id:
        raise ValueError("bank_id and rental_id are required")
    expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    if expiry.tzinfo is None:
        raise ValueError("expires_at must include a timezone")
    payload = {"v": 1, "bank_id": bank_id, "rental_id": rental_id,
               "expires_at": expiry.astimezone(timezone.utc).isoformat()}
    signature = hmac.new(secret, _canonical(payload), hashlib.sha256).hexdigest()
    return {"payload": payload, "signature": signature}


def decide_output(grant: dict | None, secret: bytes, expected_bank_id: str,
                  now: datetime | None = None, clock_trusted: bool = True) -> OutputDecision:
    """Fail closed: no grant, wrong bank, bad signature, bad clock, or expiry => off."""
    if not clock_trusted:
        return OutputDecision(False, "untrusted_clock")
    if not grant or not isinstance(grant, dict) or "payload" not in grant or "signature" not in grant:
        return OutputDecision(False, "missing_authorization")
    payload = grant["payload"]
    if not isinstance(payload, dict) or payload.get("bank_id") != expected_bank_id:
        return OutputDecision(False, "wrong_bank")
    expected = hmac.new(secret, _canonical(payload), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(str(grant["signature"]), expected):
        return OutputDecision(False, "invalid_signature")
    try:
        expiry = datetime.fromisoformat(str(payload["expires_at"]).replace("Z", "+00:00"))
        if expiry.tzinfo is None:
            raise ValueError("timezone required")
    except Exception:
        return OutputDecision(False, "invalid_expiry")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return OutputDecision(False, "untrusted_clock")
    if current.astimezone(timezone.utc) >= expiry.astimezone(timezone.utc):
        return OutputDecision(False, "rental_expired")
    return OutputDecision(True, "authorized_until_expiry")
