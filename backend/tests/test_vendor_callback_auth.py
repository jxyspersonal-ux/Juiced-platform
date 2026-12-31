"""The vendor/TERMS callback must accept its shared secret three ways so it works
with any device-management dashboard: an Authorization: Bearer header, an
X-Vendor-Token header, or a trailing URL path segment. A wrong or missing secret is
always rejected, whichever form is used."""
from test_api import client  # noqa: F401  (configures env + DB override)

GOOD = "test-vendor-callback"
BODY = {"DIDINFO": "DID-AUTH", "ACT": "heartbeat"}


def test_bearer_header_accepted(client):
    c, _ = client
    r = c.post("/api/v1/vendor/callback", headers={"Authorization": "Bearer " + GOOD}, json=BODY)
    assert r.status_code == 200
    assert r.text == "success"


def test_x_vendor_token_header_accepted(client):
    c, _ = client
    r = c.post("/api/v1/vendor/callback", headers={"X-Vendor-Token": GOOD}, json=BODY)
    assert r.status_code == 200
    assert r.text == "success"


def test_path_token_accepted(client):
    c, _ = client
    r = c.post("/api/v1/vendor/callback/" + GOOD, json=BODY)
    assert r.status_code == 200
    assert r.text == "success"


def test_missing_token_rejected(client):
    c, _ = client
    assert c.post("/api/v1/vendor/callback", json=BODY).status_code == 401


def test_wrong_bearer_rejected(client):
    c, _ = client
    assert c.post("/api/v1/vendor/callback", headers={"Authorization": "Bearer nope"}, json=BODY).status_code == 401


def test_wrong_x_vendor_token_rejected(client):
    c, _ = client
    assert c.post("/api/v1/vendor/callback", headers={"X-Vendor-Token": "nope"}, json=BODY).status_code == 401


def test_wrong_path_token_rejected(client):
    c, _ = client
    assert c.post("/api/v1/vendor/callback/nope", json=BODY).status_code == 401
