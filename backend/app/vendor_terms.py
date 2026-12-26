"""HTTPS client for the vendor TERMS/Coolink Mini Device API.

The documented operation selectors and fields are implemented. Live dispatch
is additionally gated on the vendor confirming form encoding and the callback
authentication arrangement for this particular TERMS account.
"""
import os
from dataclasses import dataclass
from urllib.parse import urlparse
import requests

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
        self.callback_auth_verified = os.getenv("JUICED_VENDOR_CALLBACK_AUTH_VERIFIED", "false").lower() == "true"

    def readiness(self):
        parsed = urlparse(self.base_url) if self.base_url else None
        ready = bool(self.enabled and self.format_verified and self.callback_auth_verified and parsed and parsed.scheme == "https" and self.app_id and self.secret_key)
        return {"configured": bool(self.base_url and self.app_id and self.secret_key),
                "https": bool(parsed and parsed.scheme == "https"), "enabled": self.enabled,
                "request_format_verified": self.format_verified, "callback_auth_verified": self.callback_auth_verified, "live_commands_allowed": ready,
                "blocked_reason": None if ready else "Verify account HTTPS endpoint, credentials, POST form encoding and callback authentication before enabling."}

    def dispatch(self, operation: str, did: str, params: dict):
        allowed = {"query_confirm", "sync_battery", "popup_confirm_with_cable"}
        if operation not in allowed:
            return VendorResult(False, operation, "Operation is not allowed in the JUICED rental flow.")
        state = self.readiness()
        if not state["live_commands_allowed"]:
            return VendorResult(False, operation, state["blocked_reason"])
        query = {"mod":"controllers", "act":"mini_api_v2", "opt":operation}
        payload = {"AppID":self.app_id, "SecretKey":self.secret_key, "did":did}
        payload.update(params)
        try:
            response = requests.post(self.base_url + "/index.php", params=query, data=payload,
                                     timeout=(5, 15), verify=True)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                return VendorResult(False, operation, "Vendor returned an unexpected response shape.")
            accepted = int(data.get("code", -1)) == 0
            # Vendor code=0 means request forwarded/accepted, not physical dispense.
            return VendorResult(accepted, operation,
                str(data.get("msg") or ("Instruction forwarded; awaiting device callback." if accepted else "Vendor rejected instruction.")), data)
        except (requests.RequestException, ValueError, TypeError) as exc:
            return VendorResult(False, operation, "Vendor request failed or returned invalid JSON; reconcile device state before retrying.")
