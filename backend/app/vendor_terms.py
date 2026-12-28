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
        ready = bool(
            self.enabled
            and self.format_verified
            and self.callback_auth_verified
            and parsed
            and parsed.scheme == "https"
            and self.app_id
            and self.secret_key
        )
        return {
            "configured": bool(self.base_url and self.app_id and self.secret_key),
            "https": bool(parsed and parsed.scheme == "https"),
            "enabled": self.enabled,
            "request_format_verified": self.format_verified,
            "callback_auth_verified": self.callback_auth_verified,
            "live_commands_allowed": ready,
            "blocked_reason": None if ready else (
                "Verify account HTTPS endpoint, credentials, POST form encoding "
                "and callback authentication before enabling."
            ),
        }

    @staticmethod
    def _validate_operation(operation: str, did: str, params: dict) -> str | None:
        if not isinstance(did, str) or not did.strip() or len(did) > 120:
            return "A valid station DID is required."
        if not isinstance(params, dict):
            return "Operation parameters must be an object."

        if operation == "query_confirm":
            if set(params) != {"slot"}:
                return "query_confirm requires only a slot parameter."
            slot = params["slot"]
            if isinstance(slot, bool) or not isinstance(slot, int) or slot < 1:
                return "query_confirm slot must be a positive integer."
        elif operation == "sync_battery":
            if params:
                return "sync_battery does not accept operation-specific parameters."
        elif operation == "popup_confirm_with_cable":
            if set(params) != {"cable", "orderid"}:
                return "popup_confirm_with_cable requires only cable and orderid."
            cable = params["cable"]
            order_id = params["orderid"]
            if isinstance(cable, bool) or not isinstance(cable, int) or cable not in (1, 2, 3):
                return "Cable type must be 1, 2 or 3."
            if isinstance(order_id, bool) or not isinstance(order_id, int) or order_id <= 0:
                return "Vendor order ID must be a positive integer."
        return None

    def dispatch(self, operation: str, did: str, params: dict):
        allowed = {"query_confirm", "sync_battery", "popup_confirm_with_cable"}
        if operation not in allowed:
            return VendorResult(False, operation, "Operation is not allowed in the JUICED rental flow.")

        invalid = self._validate_operation(operation, did, params)
        if invalid:
            return VendorResult(False, operation, invalid)

        state = self.readiness()
        if not state["live_commands_allowed"]:
            return VendorResult(False, operation, state["blocked_reason"])

        query = {"mod": "controllers", "act": "mini_api_v2", "opt": operation}
        payload = {
            "AppID": self.app_id,
            "SecretKey": self.secret_key,
            "did": did.strip(),
            **params,
        }
        try:
            response = requests.post(
                self.base_url + "/index.php",
                params=query,
                data=payload,
                timeout=(5, 15),
                verify=True,
            )
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                return VendorResult(False, operation, "Vendor returned an unexpected response shape.")
            try:
                accepted = int(data.get("code", -1)) == 0
            except (ValueError, TypeError):
                accepted = False
            # Vendor code=0 means request forwarded/accepted, not physical dispense.
            return VendorResult(
                accepted,
                operation,
                str(data.get("msg") or (
                    "Instruction forwarded; awaiting device callback."
                    if accepted else "Vendor rejected instruction."
                )),
                data,
            )
        except (requests.RequestException, ValueError, TypeError):
            return VendorResult(
                False,
                operation,
                "Vendor request failed or returned invalid JSON; reconcile device state before retrying.",
            )
