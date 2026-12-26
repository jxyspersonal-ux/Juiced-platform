"""Fail-closed vendor TERMS adapter. Exact account serialization remains unverified."""
import os
from dataclasses import dataclass
from urllib.parse import urlparse

@dataclass(frozen=True)
class VendorResult:
    accepted: bool
    operation: str
    message: str
    response: dict | None = None

class VendorTermsClient:
    def __init__(self):
        self.base_url = os.getenv("JUICED_VENDOR_BASE_URL", "").rstrip("/")
        self.app_id = os.getenv("JUICED_VENDOR_APP_ID", "")
        self.secret_key = os.getenv("JUICED_VENDOR_SECRET_KEY", "")
        self.enabled = os.getenv("JUICED_VENDOR_ENABLED", "false").lower() == "true"
        self.format_verified = os.getenv("JUICED_VENDOR_REQUEST_FORMAT_VERIFIED", "false").lower() == "true"

    def readiness(self):
        parsed = urlparse(self.base_url) if self.base_url else None
        ready = bool(self.enabled and self.format_verified and parsed and parsed.scheme == "https" and self.app_id and self.secret_key)
        return {"configured": bool(self.base_url and self.app_id and self.secret_key),
                "https": bool(parsed and parsed.scheme == "https"), "enabled": self.enabled,
                "request_format_verified": self.format_verified, "live_commands_allowed": ready,
                "blocked_reason": None if ready else "Verify vendor HTTPS endpoint, credentials, exact request encoding and callback authentication before enabling."}

    def dispatch(self, operation: str, did: str, params: dict):
        allowed = {"query_confirm", "sync_battery", "popup_confirm_with_cable"}
        if operation not in allowed:
            return VendorResult(False, operation, "Operation is not allowed in customer rental flow.")
        state = self.readiness()
        if not state["live_commands_allowed"]:
            return VendorResult(False, operation, state["blocked_reason"])
        # Do not guess request encoding. Supplier confirmation is required first.
        return VendorResult(False, operation, "Dispatch blocked until the supplier's exact request serializer is implemented and verified.")
