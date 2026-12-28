import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Rental
import app.main as main_module

ADMIN = "test-admin-token-0123456789-abcdefghijklmnop"
LEGACY = "legacy-shared-token-0123456789-abcdefghijklmnop"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", ADMIN)
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "true")
    monkeypatch.setenv("JUICED_DEVICE_TOKEN", LEGACY)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = sessions()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client, sessions
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_station(client, machine_id, station_did):
    admin = {"Authorization": f"Bearer {ADMIN}"}
    created = client.post(
        "/api/v1/admin/machines",
        headers=admin,
        json={"id": machine_id, "name": machine_id, "station_did": station_did},
    )
    assert created.status_code == 200, created.text
    provisioned = client.post(
        f"/api/v1/admin/machines/{machine_id}/device-credentials",
        headers=admin,
        json={"label": "Stripe safety test"},
    )
    assert provisioned.status_code == 200, provisioned.text
    return {"Authorization": "Bearer " + provisioned.json()["token"]}


def create_rental(client, machine_id, station_did, rental_id):
    response = client.post(
        "/api/v1/admin/rentals",
        headers={"Authorization": f"Bearer {ADMIN}"},
        json={
            "id": rental_id,
            "machine_id": machine_id,
            "station_did": station_did,
            "amount_minor": 600,
            "duration_minutes": 30,
        },
    )
    assert response.status_code == 200, response.text


def test_terminal_connection_token_rejects_legacy_shared_device_identity(client, monkeypatch):
    c, _ = client
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.terminal.ConnectionToken,
        "create",
        lambda **kwargs: calls.append(kwargs),
    )
    response = c.post(
        "/api/v1/terminal/connection-token",
        headers={"Authorization": "Bearer " + LEGACY},
    )
    assert response.status_code == 401
    assert calls == []


def test_terminal_connection_token_uses_configured_location_with_station_auth(client, monkeypatch):
    c, _ = client
    station = create_station(c, "terminal-machine-a", "DID-TERMINAL-A")
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setenv("STRIPE_TERMINAL_LOCATION_ID", "tml_test_location")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.terminal.ConnectionToken,
        "create",
        lambda **kwargs: calls.append(kwargs) or type("Token", (), {"secret": "pst_test_secret"})(),
    )

    response = c.post("/api/v1/terminal/connection-token", headers=station)
    assert response.status_code == 200
    assert response.json() == {"secret": "pst_test_secret"}
    assert calls == [{"location": "tml_test_location"}]


def test_payment_intent_rejects_foreign_station_and_mismatched_rental_station(client, monkeypatch):
    c, sessions = client
    station_a = create_station(c, "payment-machine-a", "DID-PAYMENT-A")
    create_station(c, "payment-machine-b", "DID-PAYMENT-B")
    create_rental(c, "payment-machine-b", "DID-PAYMENT-B", "rental-owned-by-b")
    create_rental(c, "payment-machine-a", "DID-PAYMENT-A", "rental-did-mismatch")
    # Simulate corrupted/stale persisted data; normal admin creation rejects this mismatch.
    db = sessions()
    db.get(Rental, "rental-did-mismatch").station_did = "DID-SPOOFED"
    db.commit()
    db.close()

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.PaymentIntent,
        "create",
        lambda **kwargs: calls.append(kwargs),
    )
    monkeypatch.setattr(
        main_module.stripe.PaymentIntent,
        "retrieve",
        lambda payment_intent_id: calls.append({"retrieve": payment_intent_id}),
    )

    foreign = c.post(
        "/api/v1/rentals/rental-owned-by-b/payment-intent",
        headers=station_a,
    )
    mismatched = c.post(
        "/api/v1/rentals/rental-did-mismatch/payment-intent",
        headers=station_a,
    )
    assert foreign.status_code == 404
    assert mismatched.status_code == 404
    assert calls == []


def test_payment_intent_is_bound_to_station_owned_rental_and_server_amount(client, monkeypatch):
    c, sessions = client
    station = create_station(c, "payment-machine-owned", "DID-PAYMENT-OWNED")
    create_rental(c, "payment-machine-owned", "DID-PAYMENT-OWNED", "rental-payment-owned")
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.PaymentIntent,
        "create",
        lambda **kwargs: calls.append(kwargs)
        or type("Intent", (), {"id": "pi_test_owned", "client_secret": "pi_test_owned_secret"})(),
    )

    response = c.post(
        "/api/v1/rentals/rental-payment-owned/payment-intent",
        headers=station,
    )
    assert response.status_code == 200
    assert response.json()["amount_minor"] == 600
    assert response.json()["payment_intent_id"] == "pi_test_owned"
    assert calls == [{
        "amount": 600,
        "currency": "usd",
        "payment_method_types": ["card_present"],
        "capture_method": "automatic",
        "metadata": {
            "rental_id": "rental-payment-owned",
            "machine_id": "payment-machine-owned",
        },
        "idempotency_key": "juiced-rental-rental-payment-owned",
    }]
    db = sessions()
    try:
        assert db.get(Rental, "rental-payment-owned").payment_intent_id == "pi_test_owned"
    finally:
        db.close()
