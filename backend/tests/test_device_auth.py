import os
from types import SimpleNamespace
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.database import Base, get_db
from app.main import app
from app.models import DeviceCredential, Machine, Rental, DeviceCommand, utcnow
import app.main as main_module
import app.dispatch as dispatch_module

ADMIN = "test-admin-token-0123456789-abcdefghijklmnop"

@pytest.fixture()
def isolated_client(monkeypatch):
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", ADMIN)
    monkeypatch.delenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", raising=False)
    monkeypatch.delenv("JUICED_DEVICE_TOKEN", raising=False)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    def override_db():
        db = sessions()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as c:
        yield c, sessions
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

def create_station(c, machine_id, did):
    response = c.post("/api/v1/admin/machines", headers={"Authorization": f"Bearer {ADMIN}"},
        json={"id":machine_id,"name":machine_id,"station_did":did})
    assert response.status_code == 200
    credential = c.post(f"/api/v1/admin/machines/{machine_id}/device-credentials",
        headers={"Authorization": f"Bearer {ADMIN}"}, json={"label":"test kiosk"})
    assert credential.status_code == 200
    return credential.json()

def test_station_credentials_are_isolated_and_reject_spoofing(isolated_client, monkeypatch):
    c, _ = isolated_client
    a = create_station(c, "machine-a", "DID-A")
    b = create_station(c, "machine-b", "DID-B")
    auth_a = {"Authorization": "Bearer " + a["token"]}
    identity = c.get("/api/v1/device/identity", headers=auth_a)
    assert identity.status_code == 200
    assert identity.json() == {"machine_id":"machine-a","station_did":"DID-A"}
    admin = {"Authorization": f"Bearer {ADMIN}"}
    rental_a = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id":"rental-station-a","machine_id":"machine-a","amount_minor":500,"duration_minutes":30})
    rental_b = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id":"rental-station-b","machine_id":"machine-b","amount_minor":500,"duration_minutes":30})
    assert rental_a.status_code == rental_b.status_code == 200

    own = c.get("/api/v1/rentals/rental-station-a", headers=auth_a)
    foreign = c.get("/api/v1/rentals/rental-station-b", headers=auth_a)
    assert own.status_code == 200
    assert foreign.status_code == 404

    monkeypatch.setenv("JUICED_LOCAL_HARDWARE_ENABLED", "true")
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "true")
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "true")
    spoof_poll = c.get("/api/v1/device/hardware/commands?station_did=DID-B", headers=auth_a)
    assert spoof_poll.status_code == 403

    spoof_event = c.post("/api/v1/device/hardware/events", headers=auth_a, json={
        "station_did":"DID-B","event_id":"spoof-event-0001","event_type":"heartbeat"})
    assert spoof_event.status_code == 403

    spoof_diagnostic = c.post("/api/v1/device/hardware/serial-diagnostics", headers=auth_a, json={
        "station_did":"DID-B","diagnostic":{"probeMode":"metadata_only_no_open_no_write"}})
    assert spoof_diagnostic.status_code == 403

def test_credential_rotation_revokes_old_token_and_keeps_station_binding(isolated_client):
    c, _ = isolated_client
    first = create_station(c, "machine-rotate", "DID-ROTATE")
    admin = {"Authorization": f"Bearer {ADMIN}"}
    rotated = c.post("/api/v1/admin/machines/machine-rotate/device-credentials",
        headers=admin, json={"label":"replacement"})
    assert rotated.status_code == 200
    assert rotated.json()["token"] != first["token"]
    assert c.get("/api/v1/rentals/nonexistent",
        headers={"Authorization":"Bearer "+first["token"]}).status_code == 401
    assert c.get("/api/v1/rentals/nonexistent",
        headers={"Authorization":"Bearer "+rotated.json()["token"]}).status_code == 404

def test_unknown_and_legacy_shared_tokens_fail_closed_by_default(isolated_client):
    c, _ = isolated_client
    assert c.get("/api/v1/rentals/anything",
        headers={"Authorization":"Bearer "+"x"*48}).status_code == 401

def test_credentials_are_hashed_and_admin_can_revoke_them(isolated_client):
    c, sessions = isolated_client
    issued = create_station(c, "machine-revoke", "DID-REVOKE")
    db = sessions()
    stored = db.query(DeviceCredential).filter_by(machine_id="machine-revoke").one()
    assert stored.token_hash != issued["token"]
    assert len(stored.token_hash) == 64
    credential_id = stored.id
    db.close()

    admin = {"Authorization": f"Bearer {ADMIN}"}
    revoked = c.post(f"/api/v1/admin/device-credentials/{credential_id}/revoke", headers=admin)
    assert revoked.status_code == 200
    assert revoked.json()["revoked"] is True
    device = {"Authorization": "Bearer " + issued["token"]}
    assert c.get("/api/v1/device/identity", headers=device).status_code == 401


def test_station_heartbeat_offline_timeout_and_reconnection(isolated_client, monkeypatch):
    c, sessions = isolated_client
    issued = create_station(c, "machine-heartbeat", "DID-HEARTBEAT")
    device = {"Authorization": "Bearer " + issued["token"]}
    admin = {"Authorization": f"Bearer {ADMIN}"}
    monkeypatch.setenv("JUICED_HEARTBEAT_TIMEOUT_SECONDS", "90")

    # A registered station with no heartbeat is not considered online.
    initial = c.get("/api/v1/admin/machines", headers=admin).json()[0]
    assert initial["status"] == "offline"
    assert initial["last_heartbeat_at"] is None

    heartbeat = {
        "station_did": "DID-HEARTBEAT",
        "event_id": "heartbeat-first-0001",
        "event_type": "heartbeat",
    }
    connected = c.post("/api/v1/device/hardware/events", headers=device, json=heartbeat)
    assert connected.status_code == 200
    assert connected.json()["duplicate"] is False
    online = c.get("/api/v1/admin/machines", headers=admin).json()[0]
    assert online["status"] == "online"
    assert online["last_heartbeat_at"] is not None

    # Simulate a station losing network for longer than the configured timeout.
    db = sessions()
    machine = db.get(Machine, "machine-heartbeat")
    machine.last_heartbeat_at = utcnow() - timedelta(seconds=120)
    db.commit()
    db.close()
    offline = c.get("/api/v1/admin/machines", headers=admin).json()[0]
    assert offline["status"] == "offline"

    # A fresh heartbeat after the interruption restores online status.
    reconnected = c.post("/api/v1/device/hardware/events", headers=device, json={
        "station_did": "DID-HEARTBEAT",
        "event_id": "heartbeat-reconnect-0002",
        "event_type": "heartbeat",
    })
    assert reconnected.status_code == 200
    assert reconnected.json()["duplicate"] is False
    recovered = c.get("/api/v1/admin/machines", headers=admin).json()[0]
    assert recovered["status"] == "online"
    assert recovered["heartbeat_age_seconds"] <= 90

    # Replayed heartbeat IDs are idempotent.
    duplicate = c.post("/api/v1/device/hardware/events", headers=device, json={
        "station_did": "DID-HEARTBEAT",
        "event_id": "heartbeat-reconnect-0002",
        "event_type": "heartbeat",
    })
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True


def test_simulated_station_completes_sandbox_payment_dispense_and_return(isolated_client, monkeypatch):
    c, sessions = isolated_client
    issued = create_station(c, "machine-e2e", "DID-E2E")
    device = {"Authorization": "Bearer " + issued["token"]}
    admin = {"Authorization": f"Bearer {ADMIN}"}
    monkeypatch.setenv("JUICED_LOCAL_HARDWARE_ENABLED", "true")
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "true")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test_only")
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setattr(dispatch_module, "SessionLocal", sessions)
    monkeypatch.setattr(main_module, "process_device_command", lambda command_id: None)

    created = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-simulated-e2e",
        "machine_id": "machine-e2e",
        "station_did": "DID-E2E",
        "slot_number": 2,
        "amount_minor": 600,
        "duration_minutes": 30,
    })
    assert created.status_code == 200

    # The app creates a test-mode card-present PaymentIntent; no live Stripe call is made.
    monkeypatch.setattr(main_module.stripe.PaymentIntent, "create", lambda **kwargs:
        SimpleNamespace(id="pi_simulated_e2e", client_secret="pi_simulated_secret"))
    intent = c.post("/api/v1/rentals/rental-simulated-e2e/payment-intent", headers=device)
    assert intent.status_code == 200
    assert intent.json()["payment_intent_id"] == "pi_simulated_e2e"

    event = SimpleNamespace(
        id="evt_simulated_e2e",
        type="payment_intent.succeeded",
        livemode=False,
        data=SimpleNamespace(object=SimpleNamespace(
            id="pi_simulated_e2e",
            amount=600,
            currency="usd",
            metadata={"rental_id": "rental-simulated-e2e", "machine_id": "machine-e2e",
                   "station_did": "DID-E2E"},
        )),
    )
    monkeypatch.setattr(main_module.stripe.Webhook, "construct_event",
        lambda payload, signature, secret: event)
    paid = c.post("/api/v1/stripe/webhook", content=b"{}", headers={
        "Stripe-Signature": "test-signature",
    })
    assert paid.status_code == 200
    assert paid.json()["device_dispatch_queued"] is True

    # Run the local outbox worker against the isolated test database.
    db = sessions()
    command = db.query(DeviceCommand).filter_by(rental_id="rental-simulated-e2e").one()
    command_id = command.id
    db.close()
    dispatch_module.process_device_command(command_id)

    polled = c.get("/api/v1/device/hardware/commands?station_did=DID-E2E", headers=device)
    assert polled.status_code == 200
    assert polled.json()["commands"][0]["operation"] == "release_slot"

    dispensed = c.post("/api/v1/device/hardware/events", headers=device, json={
        "station_did": "DID-E2E",
        "event_id": "simulated-dispense-event-0001",
        "event_type": "dispense_confirmed",
        "rental_id": "rental-simulated-e2e",
        "battery_id": "BAT-SIMULATED-01",
        "slot_number": 2,
    })
    assert dispensed.status_code == 200
    assert dispensed.json()["rental"]["status"] == "active"
    assert dispensed.json()["rental"]["payment_status"] == "succeeded"

    returned = c.post("/api/v1/device/hardware/events", headers=device, json={
        "station_did": "DID-E2E",
        "event_id": "simulated-return-event-0001",
        "event_type": "battery_returned",
        "rental_id": "rental-simulated-e2e",
        "battery_id": "BAT-SIMULATED-01",
        "slot_number": 2,
    })
    assert returned.status_code == 200
    assert returned.json()["rental"]["status"] == "returned"
    final = c.get("/api/v1/admin/rentals", headers=admin).json()[0]
    assert final["payment_status"] == "succeeded"
    assert final["status"] == "returned"
    battery = c.get("/api/v1/admin/batteries", headers=admin).json()[0]
    assert battery["status"] == "available"


def test_hardware_event_payload_is_bounded(isolated_client):
    c, sessions = isolated_client
    issued = create_station(c, "machine-payload-limit", "DID-PAYLOAD-LIMIT")
    device = {"Authorization": "Bearer " + issued["token"]}

    response = c.post("/api/v1/device/hardware/events", headers=device, json={
        "station_did": "DID-PAYLOAD-LIMIT",
        "event_id": "oversized-heartbeat-0001",
        "event_type": "heartbeat",
        "payload": {"diagnostic_blob": "x" * 17_000},
    })
    assert response.status_code == 413
    db = sessions()
    try:
        from app.models import DeviceEvent
        assert db.query(DeviceEvent).count() == 0
    finally:
        db.close()


def test_legacy_shared_token_cannot_access_station_scoped_routes(isolated_client, monkeypatch):
    c, _ = isolated_client
    issued = create_station(c, "machine-legacy-guard", "DID-LEGACY-GUARD")
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "true")
    legacy = "legacy-shared-device-token-" + "x" * 32
    monkeypatch.setenv("JUICED_DEVICE_TOKEN", legacy)
    headers = {"Authorization": "Bearer " + legacy}

    # The compatibility switch may authenticate a legacy client only as an
    # unbound identity; it must never authorize station-scoped resources.
    assert c.get("/api/v1/device/identity", headers=headers).status_code == 401
    assert c.get("/api/v1/rentals/unknown-rental", headers=headers).status_code == 401
    assert c.get("/api/v1/device/hardware/commands?station_did=DID-LEGACY-GUARD",
        headers=headers).status_code == 401
    assert c.post("/api/v1/device/hardware/events", headers=headers, json={
        "station_did": "DID-LEGACY-GUARD",
        "event_id": "legacy-event-0001",
        "event_type": "heartbeat",
    }).status_code == 401
    assert c.post("/api/v1/device/hardware/serial-diagnostics", headers=headers, json={
        "station_did": "DID-LEGACY-GUARD",
        "diagnostic": {"probeMode": "metadata_only_no_open_no_write"},
    }).status_code == 401
    assert c.post("/api/v1/terminal/connection-token", headers=headers).status_code == 401

    # The provisioned station credential continues to work.
    station_headers = {"Authorization": "Bearer " + issued["token"]}
    assert c.get("/api/v1/device/identity", headers=station_headers).status_code == 200


def test_terminal_connection_token_accepts_legacy_staging_env_names(isolated_client, monkeypatch):
    c, _ = isolated_client
    issued = create_station(c, "machine-terminal-alias", "DID-TERMINAL-ALIAS")
    monkeypatch.setenv("JUICED_STRIPE_SECRET_KEY", "sk_test_" + "x" * 32)
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_" + "x" * 32)
    monkeypatch.delenv("STRIPE_SECRET_KEY", raising=False)
    monkeypatch.setenv("JUICED_STRIPE_TERMINAL_LOCATION_ID", "tml_test_location")
    monkeypatch.delenv("STRIPE_TERMINAL_LOCATION_ID", raising=False)
    monkeypatch.setattr(main_module.stripe.terminal.ConnectionToken, "create",
        lambda **kwargs: SimpleNamespace(secret="pst_test_connection_secret"))
    response = c.post("/api/v1/terminal/connection-token",
        headers={"Authorization": "Bearer " + issued["token"]})
    assert response.status_code == 200
    assert response.json() == {"secret": "pst_test_connection_secret"}
    assert c.post("/api/v1/terminal/connection-token").status_code == 401


def test_legacy_staging_webhook_path_accepts_legacy_secret_env_name(isolated_client, monkeypatch):
    c, _ = isolated_client
    monkeypatch.setenv("JUICED_STRIPE_WEBHOOK_SECRET", "whsec_" + "x" * 32)
    monkeypatch.delenv("STRIPE_WEBHOOK_SECRET", raising=False)
    response = c.post("/api/v1/payments/webhooks/stripe", content=b"{}",
        headers={"Stripe-Signature": "invalid"})
    # 400 proves the compatibility route and JUICED_ secret alias were reached;
    # 404 would mean the configured Stripe destination still targets a missing route,
    # while 503 would mean the signing-secret alias was not read.
    assert response.status_code == 400


def test_payment_intent_is_station_scoped_and_binds_station_metadata(isolated_client, monkeypatch):
    c, _ = isolated_client
    issued_a = create_station(c, "machine-payment-a", "DID-PAYMENT-A")
    issued_b = create_station(c, "machine-payment-b", "DID-PAYMENT-B")
    admin = {"Authorization": f"Bearer {ADMIN}"}
    created = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-payment-b", "machine_id": "machine-payment-b",
        "amount_minor": 600, "duration_minutes": 30,
    })
    assert created.status_code == 200

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []
    def create_intent(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(id="pi_station_scoped", client_secret="pi_station_secret")
    monkeypatch.setattr(main_module.stripe.PaymentIntent, "create", create_intent)

    foreign = c.post("/api/v1/rentals/rental-payment-b/payment-intent",
        headers={"Authorization": "Bearer " + issued_a["token"]})
    assert foreign.status_code == 404
    assert calls == []

    own = c.post("/api/v1/rentals/rental-payment-b/payment-intent",
        headers={"Authorization": "Bearer " + issued_b["token"]})
    assert own.status_code == 200
    assert len(calls) == 1
    assert calls[0]["amount"] == 600
    assert calls[0]["currency"] == "usd"
    assert calls[0]["metadata"] == {
        "rental_id": "rental-payment-b",
        "machine_id": "machine-payment-b",
        "station_did": "DID-PAYMENT-B",
    }


def test_terminal_connection_token_requires_station_credential(isolated_client, monkeypatch):
    c, _ = isolated_client
    issued = create_station(c, "machine-terminal-token", "DID-TERMINAL-TOKEN")
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setenv("JUICED_STRIPE_TERMINAL_LOCATION_ID", "tml_test_juiced")
    calls = []
    def create_connection_token(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(secret="pst_test_connection_secret")
    monkeypatch.setattr(main_module.stripe.terminal.ConnectionToken, "create",
        create_connection_token)

    unauthenticated = c.post("/api/v1/terminal/connection-token", json={})
    assert unauthenticated.status_code == 401
    assert calls == []

    authorized = c.post("/api/v1/terminal/connection-token",
        headers={"Authorization": "Bearer " + issued["token"]}, json={})
    assert authorized.status_code == 200
    assert authorized.json() == {"secret": "pst_test_connection_secret"}
    assert calls == [{"location": "tml_test_juiced"}]


def test_existing_payment_intent_is_validated_before_reuse_or_success_reconciliation(isolated_client, monkeypatch):
    c, sessions = isolated_client
    issued = create_station(c, "machine-existing-pi", "DID-EXISTING-PI")
    admin = {"Authorization": f"Bearer {ADMIN}"}
    created = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-existing-pi", "machine_id": "machine-existing-pi",
        "amount_minor": 600, "duration_minutes": 30,
    })
    assert created.status_code == 200
    db = sessions()
    rental = db.get(Rental, "rental-existing-pi")
    rental.payment_intent_id = "pi_existing_mismatch"
    db.commit()
    db.close()

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    retrieve_calls = []
    def retrieve_intent(payment_intent_id):
        retrieve_calls.append(payment_intent_id)
        return SimpleNamespace(
            id="pi_existing_mismatch",
            status="succeeded",
            amount=900,
            currency="usd",
            client_secret="must-not-be-returned",
            metadata={
                "rental_id": "rental-existing-pi",
                "machine_id": "machine-existing-pi",
                "station_did": "DID-OTHER",
            },
        )
    monkeypatch.setattr(main_module.stripe.PaymentIntent, "retrieve", retrieve_intent)

    response = c.post("/api/v1/rentals/rental-existing-pi/payment-intent",
        headers={"Authorization": "Bearer " + issued["token"]})
    assert response.status_code == 409
    assert "must-not-be-returned" not in response.text
    assert retrieve_calls == ["pi_existing_mismatch"]

    db = sessions()
    saved = db.get(Rental, "rental-existing-pi")
    assert saved.payment_status == "unpaid"
    db.close()


def test_payment_device_token_alias_is_not_accepted_as_station_identity(isolated_client, monkeypatch):
    c, _ = isolated_client
    payment_token = "payment-device-token-that-is-not-station-bound-012345"
    monkeypatch.setenv("JUICED_PAYMENT_DEVICE_TOKEN", payment_token)
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "false")
    monkeypatch.delenv("JUICED_DEVICE_TOKEN", raising=False)

    rejected = c.get(
        "/api/v1/device/identity",
        headers={"Authorization": "Bearer " + payment_token},
    )
    assert rejected.status_code == 401

    # Even when the separate legacy compatibility switch is enabled, the
    # payment-device variable is not treated as the legacy device token.
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "true")
    monkeypatch.setenv("JUICED_DEVICE_TOKEN", "different-legacy-token-0123456789-abcdefgh")
    still_rejected = c.get(
        "/api/v1/device/identity",
        headers={"Authorization": "Bearer " + payment_token},
    )
    assert still_rejected.status_code == 401
