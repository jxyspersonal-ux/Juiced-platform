"""Route authorization conformance (FastAPI equivalent of legacy #59/#122).

Locks in that every admin and station route keeps an auth dependency, so a future
route added without `require_admin`/`require_station_device` fails CI instead of
silently exposing station credentials, payments or settlement data. The public
allowlist is explicit and checked for staleness.
"""
from fastapi.routing import APIRoute

import app.main as main_module
from app.security import require_admin, require_station_device
from test_api import client  # noqa: F401  (configures admin token + DB override)

AUTH_DEPENDENCIES = {require_admin, require_station_device}

# Routes intentionally reachable without a Depends-based auth dependency. The Stripe
# webhooks authenticate by signed-event verification and the vendor callback by a
# shared secret (Bearer header, X-Vendor-Token header, or URL path segment) checked
# inside the handler; the rest are public reads or the static dashboard shell (which
# fetches data only with an admin token supplied in-browser).
PUBLIC = {
    ("GET", "/api/v1/rental-plans"),
    ("GET", "/health"),
    ("GET", "/ready"),
    ("GET", "/admin/dashboard"),
    ("POST", "/api/v1/payments/webhooks/stripe"),
    ("POST", "/api/v1/stripe/webhook"),
    ("POST", "/api/v1/vendor/callback"),
    ("POST", "/api/v1/vendor/callback/{path_token}"),
}


def _auth_dependencies(route):
    found = set()
    stack = list(route.dependant.dependencies)
    while stack:
        dependency = stack.pop()
        if dependency.call is not None:
            found.add(dependency.call)
        stack.extend(dependency.dependencies)
    return found


def _api_routes():
    for route in main_module.app.routes:
        if isinstance(route, APIRoute):
            for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
                yield method, route.path, route


def test_every_non_public_route_declares_an_auth_dependency():
    offenders = [f"{method} {path}" for method, path, route in _api_routes()
                 if (method, path) not in PUBLIC
                 and not (AUTH_DEPENDENCIES & _auth_dependencies(route))]
    assert not offenders, "routes missing require_admin/require_station_device: " + ", ".join(offenders)


def test_public_allowlist_has_no_stale_entries():
    live = {(method, path) for method, path, _ in _api_routes()}
    stale = [f"{method} {path}" for (method, path) in PUBLIC if (method, path) not in live]
    assert not stale, "remove stale PUBLIC entries: " + ", ".join(stale)


def test_admin_namespace_is_always_admin_authenticated():
    for method, path, route in _api_routes():
        if path.startswith("/api/v1/admin/"):
            assert require_admin in _auth_dependencies(route), f"{method} {path} is not admin-authenticated"


def test_device_namespace_is_always_station_authenticated():
    for method, path, route in _api_routes():
        if path.startswith("/api/v1/device/"):
            assert require_station_device in _auth_dependencies(route), f"{method} {path} is not station-authenticated"


def test_unauthenticated_admin_read_is_rejected(client):
    # The fixture configures the admin token, so a missing bearer is 401
    # (unauthorized), not 503 (admin auth not configured).
    c, _ = client
    assert c.get("/api/v1/admin/summary").status_code == 401
    assert c.get("/api/v1/admin/rentals").status_code == 401
