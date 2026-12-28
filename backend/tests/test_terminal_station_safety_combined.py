import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

from types import SimpleNamespace

from app.models import Rental, DeviceCommand
import app.main as main_module

@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", "test-admin-token-0123456789-abcdefghijklmnop")
    monkeypatch.setenv("JUICED_DEVICE_TOKEN", "test-device-token-0123456789-abcdefghijklmnop")
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "true")
    monkeypatch.setenv("JUICED_VENDOR_CALLBACK_TOKEN", "test-vendor-callback")
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as test_client:
            yield test_client, TestingSession
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(monkeypatch):
    """Isolated in-memory API client; kept local so this focused test module is self-contained."""
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", "test-admin-token-0123456789-abcdefghijklmnop")
    monkeypatch.setenv("JUICED_DEVICE_TOKEN", "test-device-token-0123456789-abcdefghijklmnop")
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "true")
    monkeypatch.setenv("JUICED_VENDOR_CALLBACK_TOKEN", "test-vendor-callback")
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app = main_module.app
    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as test_client:
            yield test_client, testing_session
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


ADMIN = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}


def _station(client, machine_id, station_did):
    response = client.post("/api/v1/admin/machines", headers=ADMIN, json={
        "id": machine_id, "name": machine_id, "station_did": station_did,
    })
    assert response.status_code == 200, response.text
    issued = client.post(
        f"/api/v1/admin/machines/{machine_id}/device-credentials",
        headers=ADMIN, json={"label": "combined terminal safety test"},
    )
    assert issued.status_code == 200, issued.text
    return {"Authorization": "Bearer " + issued.json()["token"]}


def test_terminal_connection_token_requires_station_credential_and_test_location(client, monkeypatch):
    c, _ = client
    station = _station(c, "machine-combined-terminal", "DID-COMBINED-TERMINAL")
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setenv("JUICED_STRIPE_TERMINAL_LOCATION_ID", "tml_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.terminal.ConnectionToken, "create",
        lambda **kwargs: (calls.append(kwargs) or SimpleNamespace(secret="pst_test_secret")),
    )
    assert c.post("/api/v1/terminal/connection-token").status_code == 401
    assert calls == []
    allowed = c.post("/api/v1/terminal/connection-token", headers=station)
    assert allowed.status_code == 200
    assert allowed.json() == {"secret": "pst_test_secret"}
    assert calls == [{"location": "tml_test_juiced"}]
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_live_blocked")
    calls.clear()
    blocked = c.post("/api/v1/terminal/connection-token", headers=station)
    assert blocked.status_code == 503
    assert calls == []


def test_payment_intent_is_station_bound_and_uses_server_amount_and_metadata(client, monkeypatch):
    c, _ = client
    station_a = _station(c, "machine-combined-a", "DID-COMBINED-A")
    _station(c, "machine-combined-b", "DID-COMBINED-B")
    created = c.post("/api/v1/admin/rentals", headers=ADMIN, json={
        "id": "rental-combined-b", "machine_id": "machine-combined-b",
        "amount_minor": 900, "duration_minutes": 60,
    })
    assert created.status_code == 200
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.PaymentIntent, "create",
        lambda **kwargs: (calls.append(kwargs) or SimpleNamespace(
            id="pi_combined", client_secret="pi_combined_secret",
        )),
    )
    foreign = c.post("/api/v1/rentals/rental-combined-b/payment-intent", headers=station_a)
    assert foreign.status_code == 404
    assert calls == []
    station_b = {
        "Authorization": "Bearer " + c.post(
            "/api/v1/admin/machines/machine-combined-b/device-credentials",
            headers=ADMIN, json={"label": "owning station"},
        ).json()["token"]
    }
    own = c.post("/api/v1/rentals/rental-combined-b/payment-intent", headers=station_b)
    assert own.status_code == 200
    assert own.json()["amount_minor"] == 900
    assert calls == [{
        "amount": 900, "currency": "usd",
        "payment_method_types": ["card_present"], "capture_method": "automatic",
        "metadata": {
            "rental_id": "rental-combined-b", "machine_id": "machine-combined-b",
            "station_did": "DID-COMBINED-B",
        },
        "idempotency_key": "juiced-rental-rental-combined-b",
    }]


def test_successful_webhook_keeps_hardware_release_disabled_and_checks_station_did(client, monkeypatch):
    c, sessions = client
    _station(c, "machine-combined-gate", "DID-COMBINED-GATE")
    created = c.post("/api/v1/admin/rentals", headers=ADMIN, json={
        "id": "rental-combined-gate", "machine_id": "machine-combined-gate",
        "amount_minor": 600, "duration_minutes": 30,
    })
    assert created.status_code == 200
    db = sessions()
    rental = db.get(Rental, "rental-combined-gate")
    rental.payment_intent_id = "pi_combined_gate"
    db.commit()
    db.close()
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "false")
    monkeypatch.setenv("JUICED_LOCAL_HARDWARE_ENABLED", "false")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test")
    event = SimpleNamespace(
        id="evt_combined_gate", type="payment_intent.succeeded", livemode=False,
        data=SimpleNamespace(object=SimpleNamespace(
            id="pi_combined_gate", amount=600, currency="usd",
            metadata={
                "rental_id": "rental-combined-gate",
                "machine_id": "machine-combined-gate",
                "station_did": "DID-COMBINED-GATE",
            },
        )),
    )
    monkeypatch.setattr(
        main_module.stripe.Webhook, "construct_event",
        lambda payload, signature, secret: event,
    )
    response = c.post(
        "/api/v1/stripe/webhook", content=b"{}",
        headers={"Stripe-Signature": "test-signature"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["device_dispatch_queued"] is False
    db = sessions()
    saved = db.get(Rental, "rental-combined-gate")
    assert saved.payment_status == "succeeded"
    assert saved.status == "paid_waiting_for_dispense"
    assert saved.dispense_requested_at is None
    assert db.query(DeviceCommand).filter_by(rental_id=saved.id).count() == 0
    db.close()
