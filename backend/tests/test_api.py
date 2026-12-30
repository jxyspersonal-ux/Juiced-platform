import os
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Rental, utcnow
import app.main as main_module
import app.dispatch as dispatch_module
from app.models import DeviceCommand

@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", "test-admin-token-0123456789-abcdefghijklmnop")
    monkeypatch.setenv("JUICED_DEVICE_TOKEN", "test-device-token-0123456789-abcdefghijklmnop")
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "true")
    monkeypatch.setenv("JUICED_VENDOR_CALLBACK_TOKEN", "test-vendor-callback")
    monkeypatch.setenv("JUICED_RATE_LIMIT_HMAC_SECRET", "test-rate-limit-hmac-secret-at-least-32-chars")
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
    with TestClient(app, client=("127.0.0.1", 12345)) as test_client:
        yield test_client, TestingSession
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def station_device_headers(c, admin_headers, machine_id, label="CI station"):
    provisioned = c.post(
        f"/api/v1/admin/machines/{machine_id}/device-credentials",
        headers=admin_headers,
        json={"label": label},
    )
    assert provisioned.status_code == 200, provisioned.text
    return {"Authorization": "Bearer " + provisioned.json()["token"]}


def test_manual_reconciliation_confirms_uncertain_dispense_without_dispatch(client):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-reconcile-yes","name":"Reconcile Yes","station_did":"DID-RECON-YES"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-reconcile-yes","machine_id":"machine-reconcile-yes",
        "station_did":"DID-RECON-YES","slot_number":2,"amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-reconcile-yes")
    rental.payment_status="succeeded"
    rental.dispense_requested_at=utcnow()
    db.add(DeviceCommand(
        id="command-reconcile-yes",rental_id=rental.id,machine_id=rental.machine_id,
        station_did=rental.station_did,operation="release_slot",
        params={"slot_number":2,"cable_type":3,"rental_id":rental.id},status="uncertain"
    ))
    db.commit()
    db.close()
    response=c.post("/api/v1/admin/hardware/commands/command-reconcile-yes/reconcile",
        headers=admin,json={
            "station_did":"DID-RECON-YES","event_id":"reconcile-event-yes-1",
            "decision":"confirm_dispense","evidence_type":"manual_inspection",
            "evidence_reference":"inspection-photo-2026-01","slot_number":2,
            "battery_id":"BAT-RECON-YES","notes":"Battery physically removed and matched to slot."
        })
    assert response.status_code == 200
    assert response.json()["hardware_commands_sent"] is False
    assert response.json()["command_status"] == "completed"
    assert response.json()["rental"]["dispense_confirmed"] is True
    assert response.json()["rental"]["status"] == "active"
    duplicate=c.post("/api/v1/admin/hardware/commands/command-reconcile-yes/reconcile",
        headers=admin,json={
            "station_did":"DID-RECON-YES","event_id":"reconcile-event-yes-1",
            "decision":"confirm_dispense","evidence_type":"manual_inspection",
            "evidence_reference":"inspection-photo-2026-01","slot_number":2,
            "battery_id":"BAT-RECON-YES","notes":"Battery physically removed and matched to slot."
        })
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True
    db=sessions()
    assert db.get(DeviceCommand,"command-reconcile-yes").status == "completed"
    assert db.get(Rental,"rental-reconcile-yes").dispense_confirmed is True
    db.close()


def test_manual_reconciliation_no_dispense_never_replays_command(client):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-reconcile-no","name":"Reconcile No","station_did":"DID-RECON-NO"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-reconcile-no","machine_id":"machine-reconcile-no",
        "station_did":"DID-RECON-NO","amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-reconcile-no")
    rental.payment_status="succeeded"
    rental.dispense_requested_at=utcnow()
    db.add(DeviceCommand(
        id="command-reconcile-no",rental_id=rental.id,machine_id=rental.machine_id,
        station_did=rental.station_did,operation="release_slot",
        params={"slot_number":1,"cable_type":3,"rental_id":rental.id},status="uncertain"
    ))
    db.commit()
    db.close()
    response=c.post("/api/v1/admin/hardware/commands/command-reconcile-no/reconcile",
        headers=admin,json={
            "station_did":"DID-RECON-NO","event_id":"reconcile-event-no-1",
            "decision":"confirm_no_dispense","evidence_type":"manual_inspection",
            "evidence_reference":"inspection-log-42","notes":"No battery left the machine."
        })
    assert response.status_code == 200
    assert response.json()["hardware_commands_sent"] is False
    assert response.json()["command_status"] == "reconciled_no_dispense"
    assert response.json()["rental"]["status"] == "dispense_exception"
    assert response.json()["rental"]["dispense_confirmed"] is False
    db=sessions()
    assert db.get(DeviceCommand,"command-reconcile-no").status == "reconciled_no_dispense"
    assert db.get(Rental,"rental-reconcile-no").dispense_confirmed is False
    db.close()


def test_reconciliation_queue_lists_uncertain_commands_without_retrying(client):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-reconcile-queue","name":"Reconcile Queue","station_did":"DID-RECON-QUEUE"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-reconcile-queue","machine_id":"machine-reconcile-queue",
        "station_did":"DID-RECON-QUEUE","amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-reconcile-queue")
    db.add(DeviceCommand(
        id="command-reconcile-queue",rental_id=rental.id,machine_id=rental.machine_id,
        station_did=rental.station_did,operation="release_slot",params={},status="uncertain",
        attempts=1,result_message="Response lost; physical outcome unknown."
    ))
    db.commit()
    db.close()
    response=c.get("/api/v1/admin/hardware/reconciliation-queue",headers=admin)
    assert response.status_code == 200
    assert response.json()["automatic_retry"] is False
    item=next(row for row in response.json()["items"] if row["command_id"]=="command-reconcile-queue")
    assert item["status"] == "uncertain"
    assert item["automatic_retry"] is False
    assert item["rental"]["id"] == "rental-reconcile-queue"
    assert c.get("/api/v1/admin/hardware/reconciliation-queue").status_code == 401


def test_reconciliation_event_id_cannot_be_reused_with_changed_evidence(client):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-reconcile-idem","name":"Reconcile Idempotency","station_did":"DID-RECON-IDEM"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-reconcile-idem","machine_id":"machine-reconcile-idem",
        "station_did":"DID-RECON-IDEM","amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-reconcile-idem")
    rental.payment_status="succeeded"
    rental.dispense_requested_at=utcnow()
    db.add(DeviceCommand(
        id="command-reconcile-idem",rental_id=rental.id,machine_id=rental.machine_id,
        station_did=rental.station_did,operation="release_slot",params={},status="uncertain"
    ))
    db.commit()
    db.close()
    first={
        "station_did":"DID-RECON-IDEM","event_id":"reconcile-event-idem-1",
        "decision":"confirm_no_dispense","evidence_type":"manual_inspection",
        "evidence_reference":"inspection-a"
    }
    assert c.post("/api/v1/admin/hardware/commands/command-reconcile-idem/reconcile",
        headers=admin,json=first).status_code == 200
    changed={**first,"evidence_reference":"inspection-b"}
    conflict=c.post("/api/v1/admin/hardware/commands/command-reconcile-idem/reconcile",
        headers=admin,json=changed)
    assert conflict.status_code == 409


def test_manual_reconciliation_rejects_missing_slot_for_dispense_confirmation(client):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-reconcile-slot","name":"Reconcile Slot","station_did":"DID-RECON-SLOT"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-reconcile-slot","machine_id":"machine-reconcile-slot",
        "station_did":"DID-RECON-SLOT","amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-reconcile-slot")
    rental.payment_status="succeeded"
    rental.dispense_requested_at=utcnow()
    db.add(DeviceCommand(
        id="command-reconcile-slot",rental_id=rental.id,machine_id=rental.machine_id,
        station_did=rental.station_did,operation="release_slot",params={},status="uncertain"
    ))
    db.commit()
    db.close()
    response=c.post("/api/v1/admin/hardware/commands/command-reconcile-slot/reconcile",
        headers=admin,json={
            "station_did":"DID-RECON-SLOT","event_id":"reconcile-event-slot-1",
            "decision":"confirm_dispense","evidence_type":"manual_inspection",
            "evidence_reference":"inspection-log-43"
        })
    assert response.status_code == 400
    db=sessions()
    assert db.get(DeviceCommand,"command-reconcile-slot").status == "uncertain"
    assert db.get(Rental,"rental-reconcile-slot").dispense_confirmed is False
    db.close()


def test_admin_routes_require_admin_token(client, monkeypatch):
    c, _ = client
    assert c.get("/api/v1/admin/summary").status_code == 401
    assert c.get("/api/v1/admin/summary", headers={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}).status_code == 200
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", "short")
    assert c.get("/api/v1/admin/summary", headers={"Authorization":"Bearer short"}).status_code == 503

def test_machine_and_rental_are_persisted(client):
    c, _ = client
    headers={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    m=c.post("/api/v1/admin/machines",headers=headers,json={"id":"machine-1","name":"Break Room 1","location_name":"Break Room","station_did":"DID-1"})
    assert m.status_code == 200
    r=c.post("/api/v1/admin/rentals",headers=headers,json={"id":"rental-0001","machine_id":"machine-1","amount_minor":600,"duration_minutes":30})
    assert r.status_code == 200
    assert r.json()["device_order_id"]
    assert c.get("/api/v1/admin/rentals",headers=headers).json()[0]["id"] == "rental-0001"
    assert c.get("/api/v1/rentals/rental-0001").status_code == 401
    device=station_device_headers(c, headers, "machine-1")
    assert c.get("/api/v1/rentals/rental-0001",headers=device).json()["status"] == "awaiting_payment"

def test_retry_reuses_existing_payment_method_intent(client, monkeypatch):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-payment-reuse","name":"Payment Reuse Test","station_did":"DID-PAYMENT-REUSE"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-payment-reuse","machine_id":"machine-payment-reuse","station_did":"DID-PAYMENT-REUSE",
        "amount_minor":600,"duration_minutes":30
    })
    device=station_device_headers(c, admin, "machine-payment-reuse")
    db=sessions()
    rental=db.get(Rental,"rental-payment-reuse")
    rental.payment_intent_id="pi_retryable"
    db.commit()
    db.close()

    monkeypatch.setattr(main_module.stripe,"api_key","sk_test_juiced")
    existing=SimpleNamespace(id="pi_retryable",status="requires_payment_method",
        client_secret="pi_retryable_secret",amount=600,currency="usd",
        metadata={"rental_id":"rental-payment-reuse","machine_id":"machine-payment-reuse",
                  "station_did":"DID-PAYMENT-REUSE"})
    monkeypatch.setattr(main_module.stripe.PaymentIntent,"retrieve",lambda payment_intent_id: existing)
    create_calls=[]
    monkeypatch.setattr(main_module.stripe.PaymentIntent,"create",
        lambda **kwargs: create_calls.append(kwargs))

    response=c.post("/api/v1/rentals/rental-payment-reuse/payment-intent",headers=device)
    assert response.status_code == 200
    assert response.json() == {
        "client_secret":"pi_retryable_secret","amount_minor":600,
        "currency":"usd","payment_intent_id":"pi_retryable"
    }
    assert create_calls == []


@pytest.mark.parametrize("intent_status", ["canceled", "requires_capture"])
def test_terminal_or_unexpected_payment_intent_cannot_be_recreated(client, monkeypatch, intent_status):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-payment-retry","name":"Payment Retry Test","station_did":"DID-PAYMENT-RETRY"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-payment-retry","machine_id":"machine-payment-retry","station_did":"DID-PAYMENT-RETRY",
        "amount_minor":600,"duration_minutes":30
    })
    device=station_device_headers(c, admin, "machine-payment-retry")
    db=sessions()
    rental=db.get(Rental,"rental-payment-retry")
    rental.payment_intent_id="pi_existing_terminal"
    db.commit()
    db.close()

    monkeypatch.setattr(main_module.stripe,"api_key","sk_test_juiced")
    monkeypatch.setattr(main_module.stripe.PaymentIntent,"retrieve",
        lambda payment_intent_id: SimpleNamespace(id=payment_intent_id,status=intent_status,
            amount=600,currency="usd",
            metadata={"rental_id":"rental-payment-retry","machine_id":"machine-payment-retry",
                      "station_did":"DID-PAYMENT-RETRY"}))
    create_calls=[]
    monkeypatch.setattr(main_module.stripe.PaymentIntent,"create",
        lambda **kwargs: create_calls.append(kwargs))

    response=c.post("/api/v1/rentals/rental-payment-retry/payment-intent",headers=device)
    assert response.status_code == 409
    assert "create a new rental" in response.json()["detail"]
    assert create_calls == []
    db=sessions()
    assert db.get(Rental,"rental-payment-retry").payment_intent_id == "pi_existing_terminal"
    db.close()


def test_rental_activates_only_after_payment_and_matching_dispense(client, monkeypatch):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={"id":"machine-1","name":"Break Room 1","station_did":"DID-1"})
    created=c.post("/api/v1/admin/rentals",headers=admin,json={"id":"rental-0001","machine_id":"machine-1","station_did":"DID-1","amount_minor":600,"duration_minutes":30}).json()
    db=sessions()
    rental=db.get(Rental,"rental-0001")
    rental.payment_intent_id="pi_test_123"
    # Simulate the durable one-shot dispense request that precedes the callback.
    rental.dispense_requested_at=utcnow()
    db.add(DeviceCommand(
        id="command-test-123", rental_id=rental.id, machine_id=rental.machine_id,
        station_did="DID-1", operation="popup_confirm_with_cable",
        params={"cable":3,"orderid":int(rental.device_order_id)},
        status="accepted", attempts=1
    ))
    db.commit()
    order_id=rental.device_order_id
    db.close()

    callback=c.post("/api/v1/vendor/callback",headers={"Authorization":"Bearer test-vendor-callback"},
        json={"event_id":"device-event-1","ACT":"rent_confirm","DIDINFO":"DID-1","ORDERID":order_id,"STATUS":1,"ID":"BATTERY-001","SLOT":2})
    assert callback.status_code == 200
    assert callback.text == "success"
    admin_state=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert admin_state["status"] == "dispensed_waiting_for_payment"

    event=SimpleNamespace(id="evt_test_1",type="payment_intent.succeeded",
        livemode=False,data=SimpleNamespace(object=SimpleNamespace(id="pi_test_123",amount=600,currency="usd",metadata={"rental_id":"rental-0001","machine_id":"machine-1","station_did":"DID-1"})))
    monkeypatch.setattr(main_module.stripe.Webhook,"construct_event",lambda payload,signature,secret:event)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET","whsec_test")
    response=c.post("/api/v1/stripe/webhook",content=b"{}",headers={"Stripe-Signature":"test-signature"})
    assert response.status_code == 200
    final=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert final["status"] == "active"
    assert final["payment_status"] == "succeeded"
    assert final["activated_at"] is not None
    returned=c.post("/api/v1/vendor/callback",headers={"Authorization":"Bearer test-vendor-callback","Content-Type":"text/plain"},
        content=b"ACT:return_back;DIDINFO:DID-1;ID:BATTERY-001;SLOT:2;USABLE_BATTERY:1;")
    assert returned.status_code == 200
    assert returned.text == "success"
    after_return=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert after_return["status"] == "returned"
    batteries=c.get("/api/v1/admin/batteries",headers=admin)
    assert batteries.status_code == 200
    assert len(batteries.json()) == 1
    assert batteries.json()[0]["id"] == "BATTERY-001"
    assert batteries.json()[0]["status"] == "available"

def test_vendor_success_callback_without_dispense_request_is_rejected(client):
    c, _ = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-unsolicited","name":"Unsolicited Callback Test","station_did":"DID-UNSOLICITED"
    })
    rental=c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-unsolicited","machine_id":"machine-unsolicited",
        "station_did":"DID-UNSOLICITED","amount_minor":600,"duration_minutes":30
    }).json()
    response=c.post("/api/v1/vendor/callback",
        headers={"Authorization":"Bearer test-vendor-callback"},
        json={"ACT":"rent_confirm","DIDINFO":"DID-UNSOLICITED",
              "ORDERID":rental["device_order_id"],"STATUS":1,"ID":"BAT-UNSOLICITED"})
    assert response.status_code == 409
    state=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert state["dispense_confirmed"] is False
    assert state["activated_at"] is None


def test_vendor_callback_requires_authentication(client):
    c, _ = client
    response=c.post("/api/v1/vendor/callback",json={"DIDINFO":"DID-1","STATUS":1})
    assert response.status_code == 401

def test_dashboard_is_served(client):
    c, _ = client
    response=c.get("/admin/dashboard")
    assert response.status_code == 200
    assert "JUICED" in response.text
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"

def test_payment_first_waits_for_correlated_dispense_callback(client, monkeypatch):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={"id":"machine-2","name":"Break Room 2","station_did":"DID-2"})
    created=c.post("/api/v1/admin/rentals",headers=admin,json={"id":"rental-0002","machine_id":"machine-2","amount_minor":900,"duration_minutes":60}).json()
    db=sessions()
    rental=db.get(Rental,"rental-0002")
    rental.payment_intent_id="pi_test_456"
    db.commit()
    order_id=rental.device_order_id
    db.close()

    calls=[]
    class FakeVendor:
        def readiness(self): return {"live_commands_allowed":True,"blocked_reason":None}
        def dispatch(self,operation,did,params):
            calls.append((operation,did,params))
            return SimpleNamespace(accepted=True,message="Instruction forwarded; awaiting callback.")
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "true")
    monkeypatch.setattr(dispatch_module,"vendor",FakeVendor())
    monkeypatch.setattr(dispatch_module,"SessionLocal",sessions)
    event=SimpleNamespace(id="evt_test_2",type="payment_intent.succeeded",
        livemode=False,data=SimpleNamespace(object=SimpleNamespace(id="pi_test_456",amount=900,currency="usd",metadata={"rental_id":"rental-0002","machine_id":"machine-2","station_did":"DID-2"})))
    monkeypatch.setattr(main_module.stripe.Webhook,"construct_event",lambda payload,signature,secret:event)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET","whsec_test")
    response=c.post("/api/v1/stripe/webhook",content=b"{}",headers={"Stripe-Signature":"test-signature"})
    assert response.status_code == 200
    assert response.json()["device_dispatch_queued"] is True
    assert len(calls) == 1
    waiting=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert waiting["status"] == "paid_waiting_for_dispense"
    assert waiting["dispense_requested_at"] is not None
    command=sessions().query(DeviceCommand).filter_by(rental_id="rental-0002").one()
    assert command.status == "accepted"
    assert waiting["activated_at"] is None

    callback=c.post("/api/v1/vendor/callback",headers={"Authorization":"Bearer test-vendor-callback"},
        json={"ACT":"rent_confirm","DIDINFO":"DID-2","ORDERID":order_id,"STATUS":1,"ID":"BATTERY-002"})
    assert callback.status_code == 200
    active=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert active["status"] == "active"
    assert active["activated_at"] is not None
    duplicate=c.post("/api/v1/stripe/webhook",content=b"{}",headers={"Stripe-Signature":"test-signature"})
    assert duplicate.json()["duplicate"] is True
    assert len(calls) == 1



def test_public_rental_plan_catalog_exposes_only_fixed_duration_plans(client):
    c, _ = client
    response = c.get("/api/v1/rental-plans")
    assert response.status_code == 200
    payload = response.json()
    assert payload["currency"] == "usd"
    assert [(p["plan_id"], p["amount_minor"], p["duration_minutes"]) for p in payload["plans"]] == [
        ("30_minutes", 600, 30), ("1_hour", 900, 60), ("2_hours", 1500, 120)
    ]


def test_customer_rental_uses_server_price_and_station_identity(client):
    c, _ = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-customer-pricing","name":"Customer Pricing","station_did":"DID-CUSTOMER-PRICING"
    })
    device=station_device_headers(c,admin,"machine-customer-pricing")
    response=c.post("/api/v1/device/rentals",headers={**device,"Idempotency-Key":"checkout-customer-pricing-01"},json={
        "id":"rental-customer-pricing-01","plan_id":"1_hour","slot_number":2,"cable_type":3
    })
    assert response.status_code == 200, response.text
    assert response.json()["amount_minor"] == 900
    assert response.json()["duration_minutes"] == 60
    assert response.json()["machine_id"] == "machine-customer-pricing"
    bad=c.post("/api/v1/device/rentals",headers={**device,"Idempotency-Key":"checkout-customer-pricing-02"},json={
        "id":"rental-customer-pricing-02","plan_id":"all_day"
    })
    assert bad.status_code == 422

def test_late_payment_failure_webhook_cannot_downgrade_success(client, monkeypatch):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-webhook-order","name":"Webhook Order Test","station_did":"DID-WEBHOOK-ORDER"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-webhook-order","machine_id":"machine-webhook-order",
        "amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-webhook-order")
    rental.payment_intent_id="pi_webhook_order"
    db.commit()
    db.close()
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET","whsec_test")

    event=SimpleNamespace(id="evt_payment_succeeded",type="payment_intent.succeeded",
        livemode=False,data=SimpleNamespace(object=SimpleNamespace(id="pi_webhook_order",amount=600,currency="usd",
            metadata={"rental_id":"rental-webhook-order","machine_id":"machine-webhook-order","station_did":"DID-WEBHOOK-ORDER"})))
    monkeypatch.setattr(main_module.stripe.Webhook,"construct_event",
        lambda payload,signature,secret:event)
    succeeded=c.post("/api/v1/stripe/webhook",content=b"{}",
        headers={"Stripe-Signature":"test-signature"})
    assert succeeded.status_code == 200

    event.id="evt_late_payment_failed"
    event.type="payment_intent.payment_failed"
    failed=c.post("/api/v1/stripe/webhook",content=b"{}",
        headers={"Stripe-Signature":"test-signature"})
    assert failed.status_code == 200
    state=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert state["payment_status"] == "succeeded"
    assert state["status"] == "paid_waiting_for_dispense"


def test_serial_diagnostics_are_authenticated_read_only_and_idempotent(client):
    c, sessions = client
    payload={
        "station_did":"TS58-TEST-01",
        "diagnostic":{
            "diagnosticVersion":1,
            "deviceModel":"TS58",
            "androidRelease":"10",
            "sdkInt":29,
            "devDirectoryExists":True,
            "devDirectoryReadable":False,
            "serialNativeLibraryBundled":False,
            "candidates":[{"path":"/dev/ttyS1","exists":True,"isFile":True,"canRead":False,"canWrite":False}],
            "probeMode":"metadata_only_no_open_no_write"
        }
    }
    assert c.post("/api/v1/device/hardware/serial-diagnostics",json=payload).status_code == 401
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={"id":"machine-serial-diagnostics","name":"Serial Diagnostics","station_did":"TS58-TEST-01"})
    headers=station_device_headers(c, admin, "machine-serial-diagnostics")
    first=c.post("/api/v1/device/hardware/serial-diagnostics",headers=headers,json=payload)
    assert first.status_code == 200
    assert first.json()["hardware_commands_sent"] is False
    second=c.post("/api/v1/device/hardware/serial-diagnostics",headers=headers,json=payload)
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    from app.models import DeviceEvent
    db=sessions()
    rows=db.query(DeviceEvent).filter_by(event_type="serial_path_diagnostic").all()
    assert len(rows) == 1
    assert rows[0].station_did == "TS58-TEST-01"
    db.close()
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    reports=c.get("/api/v1/admin/hardware/serial-diagnostics",headers=admin)
    assert reports.status_code == 200
    assert reports.json()[0]["station_did"] == "TS58-TEST-01"


def test_serial_diagnostics_reject_any_active_probe_mode(client):
    c, _ = client
    payload={"station_did":"TS58-TEST-01","diagnostic":{"probeMode":"serial_write_enabled"}}
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={"id":"machine-serial-active","name":"machine-serial-active","station_did":"TS58-TEST-01"})
    device=station_device_headers(c, admin, "machine-serial-active")
    response=c.post("/api/v1/device/hardware/serial-diagnostics",headers=device,json=payload)
    assert response.status_code == 400

def test_serial_diagnostics_reject_unexpected_device_paths(client):
    c, _ = client
    payload={"station_did":"TS58-TEST-01","diagnostic":{
        "probeMode":"metadata_only_no_open_no_write",
        "candidates":[{"path":"/dev/ttyUSB0","exists":True}]
    }}
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={"id":"machine-serial-path","name":"machine-serial-path","station_did":"TS58-TEST-01"})
    device=station_device_headers(c, admin, "machine-serial-path")
    response=c.post("/api/v1/device/hardware/serial-diagnostics",headers=device,json=payload)
    assert response.status_code == 400


def test_serial_diagnostics_reject_oversized_payload(client):
    c, _ = client
    payload={"station_did":"TS58-TEST-01","diagnostic":{
        "probeMode":"metadata_only_no_open_no_write",
        "padding":"x" * 17_000
    }}
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={"id":"machine-serial-size","name":"machine-serial-size","station_did":"TS58-TEST-01"})
    device=station_device_headers(c, admin, "machine-serial-size")
    response=c.post("/api/v1/device/hardware/serial-diagnostics",headers=device,json=payload)
    assert response.status_code == 413


def test_local_hardware_events_reconcile_stripe_dispense_and_return(client, monkeypatch):
    c, sessions = client
    monkeypatch.setattr(dispatch_module, "SessionLocal", sessions)
    monkeypatch.setenv("JUICED_LOCAL_HARDWARE_ENABLED", "true")
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "true")
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "true")
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-local","name":"TS58 Local","station_did":"DID-LOCAL"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-local-01","machine_id":"machine-local","station_did":"DID-LOCAL",
        "slot_number":2,"amount_minor":600,"duration_minutes":30
    })
    device=station_device_headers(c, admin, "machine-local")
    db=sessions()
    rental=db.get(Rental,"rental-local-01")
    rental.payment_intent_id="pi_local_01"
    db.commit()
    db.close()

    stripe_event=SimpleNamespace(id="evt_local_01",type="payment_intent.succeeded",livemode=False,
        data=SimpleNamespace(object=SimpleNamespace(id="pi_local_01",amount=600,currency="usd",
            metadata={"rental_id":"rental-local-01","machine_id":"machine-local","station_did":"DID-LOCAL"})))
    monkeypatch.setattr(main_module.stripe.Webhook,"construct_event",lambda payload,signature,secret:stripe_event)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET","whsec_test")
    response=c.post("/api/v1/stripe/webhook",content=b"{}",headers={"Stripe-Signature":"test-signature"})
    assert response.status_code == 200
    assert response.json()["device_dispatch_queued"] is True

    pending=sessions().query(DeviceCommand).filter_by(rental_id="rental-local-01").one()
    assert pending.operation == "release_slot"
    assert pending.status == "awaiting_station"
    assert c.get("/api/v1/admin/rentals",headers=admin).json()[0]["payment_status"] == "succeeded"

    polled=c.get("/api/v1/device/hardware/commands?station_did=DID-LOCAL",headers=device)
    assert polled.status_code == 200
    command_payload=polled.json()["commands"][0]
    assert command_payload["operation"] == "release_slot"

    # A lost poll response is recovered by polling again: the same command ID
    # and payload are replayed rather than consumed or replaced.
    replay=c.get("/api/v1/device/hardware/commands?station_did=DID-LOCAL",headers=device)
    assert replay.status_code == 200
    assert replay.json()["commands"][0] == command_payload

    # Station acknowledges only after durably recording command_id locally.
    ack_url=f"/api/v1/device/hardware/commands/{command_payload['command_id']}/ack?station_did=DID-LOCAL"
    acknowledged=c.post(ack_url,headers=device)
    assert acknowledged.status_code == 200
    assert acknowledged.json()["physical_dispense_confirmed"] is False
    duplicate_ack=c.post(ack_url,headers=device)
    assert duplicate_ack.status_code == 200
    assert duplicate_ack.json()["duplicate"] is True

    # A lost acknowledgement response is also recoverable: the same command
    # remains visible until the physical result is reported.
    after_ack=c.get("/api/v1/device/hardware/commands?station_did=DID-LOCAL",headers=device)
    assert after_ack.status_code == 200
    assert after_ack.json()["commands"][0] == command_payload

    dispense=c.post("/api/v1/device/hardware/events",headers=device,json={
        "station_did":"DID-LOCAL","event_id":"device-dispense-0001",
        "event_type":"dispense_confirmed","rental_id":"rental-local-01",
        "battery_id":"BAT-LOCAL-01","slot_number":2
    })
    assert dispense.status_code == 200
    assert dispense.json()["rental"]["status"] == "active"
    assert dispense.json()["rental"]["payment_status"] == "succeeded"

    duplicate=c.post("/api/v1/device/hardware/events",headers=device,json={
        "station_did":"DID-LOCAL","event_id":"device-dispense-0001",
        "event_type":"dispense_confirmed","rental_id":"rental-local-01",
        "battery_id":"BAT-LOCAL-01","slot_number":2
    })
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True

    returned=c.post("/api/v1/device/hardware/events",headers=device,json={
        "station_did":"DID-LOCAL","event_id":"device-return-0001",
        "event_type":"battery_returned","rental_id":"rental-local-01",
        "battery_id":"BAT-LOCAL-01","slot_number":2
    })
    assert returned.status_code == 200
    assert returned.json()["rental"]["status"] == "returned"


def test_hardware_release_master_gate_blocks_command_creation_and_station_poll(client, monkeypatch):
    c, sessions = client
    monkeypatch.setenv("JUICED_LOCAL_HARDWARE_ENABLED", "true")
    monkeypatch.delenv("JUICED_HARDWARE_RELEASE_ENABLED", raising=False)
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-release-locked","name":"Release Locked","station_did":"DID-RELEASE-LOCKED"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-release-locked","machine_id":"machine-release-locked",
        "station_did":"DID-RELEASE-LOCKED","slot_number":2,
        "amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-release-locked")
    rental.payment_status="succeeded"
    db.commit()
    db.close()

    requested=c.post("/api/v1/admin/rentals/rental-release-locked/dispense",headers=admin,json={})
    assert requested.status_code == 200
    assert requested.json()["queued"] is False
    assert "master safety gate" in requested.json()["message"]

    db=sessions()
    assert db.query(DeviceCommand).filter_by(rental_id="rental-release-locked").count() == 0
    db.close()
    device=station_device_headers(c,admin,"machine-release-locked")
    poll=c.get("/api/v1/device/hardware/commands?station_did=DID-RELEASE-LOCKED",headers=device)
    assert poll.status_code == 503


def test_local_hardware_commands_are_disabled_by_default(client, monkeypatch):
    c, _ = client
    monkeypatch.delenv("JUICED_LOCAL_HARDWARE_ENABLED", raising=False)
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={"id":"machine-local-disabled","name":"Local Disabled","station_did":"DID-LOCAL"})
    device=station_device_headers(c, admin, "machine-local-disabled")
    response=c.get("/api/v1/device/hardware/commands?station_did=DID-LOCAL",headers=device)
    assert response.status_code == 503


def test_station_credential_provision_identity_and_revocation(client):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    created = c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-credential-01",
        "name": "Credential Contract Test",
        "station_did": "DID-CREDENTIAL-01",
    })
    assert created.status_code == 200

    provisioned = c.post(
        "/api/v1/admin/machines/machine-credential-01/device-credentials",
        headers=admin,
        json={"label": "CI station credential"},
    )
    assert provisioned.status_code == 200
    body = provisioned.json()
    assert body["station_did"] == "DID-CREDENTIAL-01"
    assert len(body["token"]) >= 32

    device = {"Authorization": "Bearer " + body["token"]}
    identity = c.get("/api/v1/device/identity", headers=device)
    assert identity.status_code == 200
    assert identity.json() == {
        "machine_id": "machine-credential-01",
        "station_did": "DID-CREDENTIAL-01",
    }

    rental = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-credential-01",
        "machine_id": "machine-credential-01",
        "amount_minor": 600,
        "duration_minutes": 30,
    })
    assert rental.status_code == 200
    status = c.get("/api/v1/rentals/rental-credential-01", headers=device)
    assert status.status_code == 200
    assert status.json()["station_did"] == "DID-CREDENTIAL-01"

    revoked = c.post(
        f"/api/v1/admin/device-credentials/{body['credential_id']}/revoke",
        headers=admin,
    )
    assert revoked.status_code == 200
    assert revoked.json()["revoked"] is True
    assert c.get("/api/v1/device/identity", headers=device).status_code == 401


def test_station_credential_rotation_revokes_previous_token(client):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    created = c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-credential-rotate",
        "name": "Credential Rotation Test",
        "station_did": "DID-CREDENTIAL-ROTATE",
    })
    assert created.status_code == 200
    endpoint = "/api/v1/admin/machines/machine-credential-rotate/device-credentials"
    first = c.post(endpoint, headers=admin, json={"label": "first"}).json()
    second = c.post(endpoint, headers=admin, json={"label": "rotated"}).json()

    assert c.get("/api/v1/device/identity", headers={
        "Authorization": "Bearer " + first["token"]
    }).status_code == 401
    current = c.get("/api/v1/device/identity", headers={
        "Authorization": "Bearer " + second["token"]
    })
    assert current.status_code == 200
    assert current.json()["station_did"] == "DID-CREDENTIAL-ROTATE"


def test_vendor_callback_rejects_oversized_request_body(client):
    c, _ = client
    response = c.post(
        "/api/v1/vendor/callback",
        content=b"x" * 17_000,
        headers={
            "Authorization": "Bearer test-vendor-callback",
            "Content-Type": "text/plain",
        },
    )
    assert response.status_code == 413

def test_vendor_failure_callback_without_matching_dispense_request_does_not_mutate_rental(client):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-failure-callback",
        "name": "Failure Callback Correlation",
        "station_did": "DID-FAILURE-CALLBACK",
    })
    rental = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-failure-callback",
        "machine_id": "machine-failure-callback",
        "station_did": "DID-FAILURE-CALLBACK",
        "amount_minor": 600,
        "duration_minutes": 30,
    }).json()

    response = c.post(
        "/api/v1/vendor/callback",
        headers={"Authorization": "Bearer test-vendor-callback"},
        json={
            "ACT": "rent_confirm",
            "DIDINFO": "DID-FAILURE-CALLBACK",
            "ORDERID": rental["device_order_id"],
            "STATUS": 3,
        },
    )
    assert response.status_code == 200
    state = c.get("/api/v1/admin/rentals", headers=admin).json()[0]
    assert state["status"] == "awaiting_payment"
    assert state["dispense_requested_at"] is None
    assert state["dispense_confirmed"] is False

def test_vendor_heartbeat_repeats_are_not_suppressed_by_payload_fingerprint(client):
    c, sessions = client
    headers = {"Authorization": "Bearer test-vendor-callback", "Content-Type": "application/json"}
    first = c.post(
        "/api/v1/vendor/callback",
        headers=headers,
        content=b'{"ACT":"heartbeat","DIDINFO":"DID-IDEMPOTENT","STATUS":1}',
    )
    second = c.post(
        "/api/v1/vendor/callback",
        headers=headers,
        content=b'{ "STATUS": 1, "DIDINFO": "DID-IDEMPOTENT", "ACT": "heartbeat" }',
    )
    assert first.status_code == 200 and first.text == "success"
    assert second.status_code == 200 and second.text == "success"

    from app.models import DeviceEvent
    db = sessions()
    rows = db.query(DeviceEvent).filter_by(station_did="DID-IDEMPOTENT").all()
    assert len(rows) == 2
    db.close()

def test_local_dispense_failure_requires_matching_delivered_command(client, monkeypatch):
    c, sessions = client
    monkeypatch.setenv("JUICED_LOCAL_HARDWARE_ENABLED", "true")
    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "true")
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-failed-event","name":"Failure Event","station_did":"DID-FAILED-EVENT"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-failed-event","machine_id":"machine-failed-event",
        "station_did":"DID-FAILED-EVENT","slot_number":1,
        "amount_minor":600,"duration_minutes":30
    })
    device=station_device_headers(c, admin, "machine-failed-event")
    db=sessions()
    rental=db.get(Rental,"rental-failed-event")
    rental.payment_status="succeeded"
    db.commit()
    db.close()

    rejected=c.post("/api/v1/device/hardware/events",headers=device,json={
        "station_did":"DID-FAILED-EVENT","event_id":"failed-unsolicited-0001",
        "event_type":"dispense_failed","rental_id":"rental-failed-event"
    })
    assert rejected.status_code == 409
    state=c.get("/api/v1/admin/rentals",headers=admin).json()[0]
    assert state["status"] == "awaiting_payment"



def test_vendor_callback_event_id_is_deduplicated(client):
    c, sessions = client
    headers={"Authorization":"Bearer test-vendor-callback","Content-Type":"application/json"}
    payload={"ACT":"return_key","DIDINFO":"DID-EVENT-ID","EVENTID":"supplier-event-001","STATUS":1}
    first=c.post("/api/v1/vendor/callback",headers=headers,json=payload)
    second=c.post("/api/v1/vendor/callback",headers=headers,json={**payload,"IGNORED_FORMATTING_VARIANT":"same event"})
    assert first.status_code == 200 and second.status_code == 200
    from app.models import DeviceEvent
    db=sessions()
    rows=db.query(DeviceEvent).filter_by(station_did="DID-EVENT-ID").all()
    assert len(rows) == 1
    db.close()



@pytest.mark.parametrize("field,value", [
    ("id", "pi_wrong_intent"),
    ("amount", 1),
    ("currency", "eur"),
    ("metadata", {"rental_id":"rental-other-rental","machine_id":"machine-webhook-guard","station_did":"DID-WEBHOOK-GUARD"}),
    ("metadata", {"rental_id":"rental-webhook-guard","machine_id":"machine-other","station_did":"DID-WEBHOOK-GUARD"}),
    ("metadata", {"rental_id":"rental-webhook-guard","machine_id":"machine-webhook-guard","station_did":"DID-OTHER"}),
])
def test_stripe_webhook_rejects_payment_intent_mismatch_without_dispatch(client, monkeypatch, field, value):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-webhook-guard","name":"Webhook Guard","station_did":"DID-WEBHOOK-GUARD"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-webhook-guard","machine_id":"machine-webhook-guard",
        "amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-webhook-guard")
    rental.payment_intent_id="pi_webhook_guard"
    db.commit()
    db.close()

    intent={"id":"pi_webhook_guard","amount":600,"currency":"usd",
            "metadata":{"rental_id":"rental-webhook-guard","machine_id":"machine-webhook-guard",
                       "station_did":"DID-WEBHOOK-GUARD"}}
    intent[field]=value
    event=SimpleNamespace(id="evt_webhook_guard_"+field,type="payment_intent.succeeded",
        livemode=False,data=SimpleNamespace(object=SimpleNamespace(**intent)))
    monkeypatch.setattr(main_module.stripe.Webhook,"construct_event",lambda payload,signature,secret:event)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET","whsec_test")
    response=c.post("/api/v1/stripe/webhook",content=b"{}",headers={"Stripe-Signature":"test-signature"})
    assert response.status_code == 400
    db=sessions()
    saved=db.get(Rental,"rental-webhook-guard")
    assert saved.payment_status == "unpaid"
    assert db.query(DeviceCommand).filter_by(rental_id="rental-webhook-guard").count() == 0
    db.close()


def test_stripe_webhook_rejects_live_mode_event_without_mutation(client, monkeypatch):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-live-event","name":"Live Event Guard","station_did":"DID-LIVE-EVENT"
    })
    c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-live-event","machine_id":"machine-live-event",
        "amount_minor":600,"duration_minutes":30
    })
    db=sessions()
    rental=db.get(Rental,"rental-live-event")
    rental.payment_intent_id="pi_live_event"
    db.commit()
    db.close()
    event=SimpleNamespace(id="evt_live_mode",type="payment_intent.succeeded",livemode=True,
        data=SimpleNamespace(object=SimpleNamespace(id="pi_live_event",amount=600,currency="usd",
            metadata={"rental_id":"rental-live-event","machine_id":"machine-live-event","station_did":"DID-LIVE-EVENT"})))
    monkeypatch.setattr(main_module.stripe.Webhook,"construct_event",lambda payload,signature,secret:event)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET","whsec_test")
    response=c.post("/api/v1/stripe/webhook",content=b"{}",headers={"Stripe-Signature":"test-signature"})
    assert response.status_code == 400
    db=sessions()
    saved=db.get(Rental,"rental-live-event")
    assert saved.payment_status == "unpaid"
    assert db.query(DeviceCommand).filter_by(rental_id="rental-live-event").count() == 0
    db.close()



def test_customer_rental_idempotency_returns_original_on_retry_and_rejects_changed_request(client):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-rental-idem","name":"Rental Idempotency","station_did":"DID-RENTAL-IDEM"
    })
    device=station_device_headers(c,admin,"machine-rental-idem")
    headers={**device,"Idempotency-Key":"checkout-idempotency-0001"}
    first=c.post("/api/v1/device/rentals",headers=headers,json={
        "id":"rental-idempotency-first","plan_id":"1_hour","slot_number":2,"cable_type":3
    })
    assert first.status_code == 200, first.text
    retry=c.post("/api/v1/device/rentals",headers=headers,json={
        "id":"rental-idempotency-new-id","plan_id":"1_hour","slot_number":2,"cable_type":3
    })
    assert retry.status_code == 200, retry.text
    assert retry.json()["id"] == first.json()["id"]
    assert retry.json()["amount_minor"] == 900
    db=sessions()
    assert db.query(Rental).filter_by(machine_id="machine-rental-idem").count() == 1
    db.close()

    changed=c.post("/api/v1/device/rentals",headers=headers,json={
        "id":"rental-idempotency-changed","plan_id":"2_hours","slot_number":2,"cable_type":3
    })
    assert changed.status_code == 409
    db=sessions()
    assert db.query(Rental).filter_by(machine_id="machine-rental-idem").count() == 1
    db.close()


def test_customer_rental_requires_idempotency_key(client):
    c, _ = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-rental-idem-required","name":"Rental Idempotency Required","station_did":"DID-RENTAL-IDEM-REQ"
    })
    device=station_device_headers(c,admin,"machine-rental-idem-required")
    response=c.post("/api/v1/device/rentals",headers=device,json={
        "id":"rental-idempotency-required","plan_id":"30_minutes"
    })
    assert response.status_code == 422


def test_readiness_checks_database_without_mutating_it(client):
    c, _ = client
    response = c.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"ready": True, "service": "juiced-api"}


def test_readiness_fails_closed_without_leaking_database_errors(client, monkeypatch):
    c, _ = client
    def unavailable():
        raise OSError("sensitive database path and connection details")
    monkeypatch.setattr(main_module.engine, "connect", unavailable)
    response = c.get("/ready")
    assert response.status_code == 503
    assert response.json() == {"detail": "Service not ready"}
    assert "sensitive" not in response.text
    # Liveness is deliberately independent of database readiness.
    live = c.get("/health")
    assert live.status_code == 200
    assert live.json()["ok"] is True


def test_rental_status_is_station_scoped_and_hides_existence(client):
    c, _ = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    for machine_id, station_did in (
        ("machine-rental-owner", "DID-RENTAL-OWNER"),
        ("machine-rental-other", "DID-RENTAL-OTHER"),
    ):
        created=c.post("/api/v1/admin/machines",headers=admin,json={
            "id":machine_id,"name":machine_id,"station_did":station_did
        })
        assert created.status_code == 200
    created_rental=c.post("/api/v1/admin/rentals",headers=admin,json={
        "id":"rental-private-scope","machine_id":"machine-rental-owner",
        "station_did":"DID-RENTAL-OWNER","amount_minor":600,"duration_minutes":30
    })
    assert created_rental.status_code == 200
    owner=station_device_headers(c,admin,"machine-rental-owner")
    other=station_device_headers(c,admin,"machine-rental-other")
    assert c.get("/api/v1/rentals/rental-private-scope").status_code == 401
    assert c.get("/api/v1/rentals/rental-private-scope",headers=owner).status_code == 200
    inaccessible=c.get("/api/v1/rentals/rental-private-scope",headers=other)
    nonexistent=c.get("/api/v1/rentals/rental-does-not-exist",headers=other)
    assert inaccessible.status_code == nonexistent.status_code == 404
    assert inaccessible.json() == nonexistent.json() == {"detail":"Rental not found"}


@pytest.mark.parametrize("path,expected_status", [
    ("/api/v1/rental-plans", 200),
    ("/route-that-does-not-exist", 404),
])
def test_security_headers_apply_to_success_and_error_responses(client, path, expected_status):
    c, _ = client
    response = c.get(path)
    assert response.status_code == expected_status
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
    csp = response.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in csp
    assert "base-uri 'none'" in csp
    assert "default-src 'self'" in csp
    assert "https:" not in csp
    # TLS termination is deployment-specific; local HTTP must not advertise HSTS.
    assert "Strict-Transport-Security" not in response.headers


def test_openapi_documents_every_registered_http_route():
    """Keep FastAPI's published contract in sync with registered API routes."""
    schema = app.openapi()
    documented = schema["paths"]
    methods = {"get", "post", "put", "patch", "delete", "options", "head"}

    missing = []
    for route in app.routes:
        path = getattr(route, "path", None)
        route_methods = getattr(route, "methods", None) or set()
        if not path or getattr(route, "include_in_schema", True) is False:
            continue
        for method in route_methods:
            if method.lower() in methods and method.lower() not in documented.get(path, {}):
                missing.append(f"{method.upper()} {path}")

    assert not missing, "Registered routes missing from OpenAPI: " + ", ".join(sorted(missing))
    assert "/api/v1/rental-plans" in documented
    assert "get" in documented["/api/v1/rental-plans"]
    assert "/api/v1/device/rentals" in documented
    assert "post" in documented["/api/v1/device/rentals"]


def test_public_quote_and_rental_endpoints_have_independent_limits(client, monkeypatch):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-rate-limit", "name": "Rate Limit", "station_did": "DID-RATE-LIMIT"
    })
    device = station_device_headers(c, admin, "machine-rate-limit")
    monkeypatch.setenv("JUICED_QUOTE_CLIENT_LIMIT", "1")
    monkeypatch.setenv("JUICED_QUOTE_MACHINE_LIMIT", "10")
    quote = {"plan_id": "30_minutes"}
    first = c.post("/api/v1/rentals/quote", headers=device, json=quote)
    assert first.status_code == 200, first.text
    blocked = c.post("/api/v1/rentals/quote", headers=device, json=quote)
    assert blocked.status_code == 429
    assert blocked.json()["detail"]["error"] == "rate_limit_exceeded"
    assert int(blocked.headers["Retry-After"]) >= 1

    monkeypatch.setenv("JUICED_RENTAL_CLIENT_LIMIT", "1")
    monkeypatch.setenv("JUICED_RENTAL_MACHINE_LIMIT", "10")
    rental = c.post("/api/v1/device/rentals", headers={**device, "Idempotency-Key": "rate-limit-rental-key-1"},
                    json={"id": "rental-rate-limit-1", "plan_id": "30_minutes"})
    assert rental.status_code == 200, rental.text
    blocked_rental = c.post("/api/v1/device/rentals", headers={**device, "Idempotency-Key": "rate-limit-rental-key-2"},
                            json={"id": "rental-rate-limit-2", "plan_id": "30_minutes"})
    assert blocked_rental.status_code == 429


def test_matching_idempotent_rental_retry_bypasses_rate_limit(client, monkeypatch):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-idempotent-limit", "name": "Idempotent Limit", "station_did": "DID-IDEMPOTENT-LIMIT"
    })
    device = station_device_headers(c, admin, "machine-idempotent-limit")
    monkeypatch.setenv("JUICED_RENTAL_CLIENT_LIMIT", "1")
    monkeypatch.setenv("JUICED_RENTAL_MACHINE_LIMIT", "10")
    headers = {**device, "Idempotency-Key": "same-idempotency-key-123"}
    first = c.post("/api/v1/device/rentals", headers=headers,
                   json={"id": "rental-idempotent-limit-1", "plan_id": "30_minutes"})
    assert first.status_code == 200, first.text
    replay = c.post("/api/v1/device/rentals", headers=headers,
                    json={"id": "rental-idempotent-limit-2", "plan_id": "30_minutes"})
    assert replay.status_code == 200, replay.text
    assert replay.json()["id"] == "rental-idempotent-limit-1"


def test_admin_inventory_register_is_read_only_filtered_and_does_not_claim_presence(client):
    c, sessions = client
    admin={"Authorization":"Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-inventory-a","name":"Inventory A","station_did":"DID-INVENTORY-A"
    })
    c.post("/api/v1/admin/machines",headers=admin,json={
        "id":"machine-inventory-b","name":"Inventory B","station_did":"DID-INVENTORY-B"
    })
    db=sessions()
    db.add_all([
        main_module.Battery(id="BAT-INV-1",station_did="DID-INVENTORY-A",
            machine_id="machine-inventory-a",slot_number=1,status="available"),
        main_module.Battery(id="BAT-INV-2",station_did="DID-INVENTORY-A",
            machine_id="machine-inventory-a",slot_number=2,status="rented"),
        main_module.Battery(id="BAT-INV-3",station_did="DID-INVENTORY-B",
            machine_id="machine-inventory-b",slot_number=1,status="damaged"),
    ])
    db.commit()
    before=db.query(main_module.Battery).count()
    db.close()

    unauthorized=c.get("/api/v1/admin/inventory")
    assert unauthorized.status_code == 401

    response=c.get("/api/v1/admin/inventory?station_did=DID-INVENTORY-A",
        headers=admin)
    assert response.status_code == 200
    body=response.json()
    assert [item["battery_id"] for item in body["items"]] == ["BAT-INV-1","BAT-INV-2"]
    assert body["counts_in_result"] == {"available":1,"rented":1}
    assert all(item["physical_presence_confirmed"] is False for item in body["items"])
    assert body["physical_presence_confirmed"] is False

    filtered=c.get("/api/v1/admin/inventory?machine_id=machine-inventory-b&status=damaged",
        headers=admin)
    assert filtered.status_code == 200
    assert [item["battery_id"] for item in filtered.json()["items"]] == ["BAT-INV-3"]

    db=sessions()
    assert db.query(main_module.Battery).count() == before
    assert db.get(main_module.Battery,"BAT-INV-1").status == "available"
    db.close()


def test_request_id_is_validated_returned_and_logs_exclude_secrets(client, caplog):
    import json
    import logging

    c, _ = client
    caplog.set_level(logging.INFO, logger="juiced.request")
    response = c.get(
        "/api/v1/rental-plans?private_query=do-not-log",
        headers={
            "X-Request-ID": "not-a-valid-id",
            "Authorization": "Bearer test-admin-token-should-never-appear",
        },
    )
    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    assert len(request_id) == 36
    record = next(
        json.loads(item.message)
        for item in caplog.records
        if item.name == "juiced.request" and '"event":"http_request"' in item.message
    )
    assert record["request_id"] == request_id
    assert record["method"] == "GET"
    assert record["route"] == "/api/v1/rental-plans"
    assert record["status_code"] == 200
    assert all("private_query" not in item.message for item in caplog.records if item.name == "juiced.request")
    assert all("test-admin-token" not in item.message for item in caplog.records if item.name == "juiced.request")


def test_terminal_connection_token_requires_station_identity_and_test_location(client, monkeypatch):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    created = c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-terminal-token", "name": "Terminal Token Station",
        "station_did": "DID-TERMINAL-TOKEN",
    })
    assert created.status_code == 200
    station = station_device_headers(c, admin, "machine-terminal-token")

    # The compatibility shared token must not be accepted for a station API.
    legacy = {"Authorization": "Bearer test-device-token-0123456789-abcdefghijklmnop"}
    assert c.post("/api/v1/terminal/connection-token", headers=legacy).status_code == 401

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    monkeypatch.setenv("STRIPE_TERMINAL_LOCATION_ID", "tml_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.terminal.ConnectionToken,
        "create",
        lambda **kwargs: (calls.append(kwargs) or SimpleNamespace(secret="ct_test_secret")),
    )
    response = c.post("/api/v1/terminal/connection-token", headers=station)
    assert response.status_code == 200
    assert response.json() == {"secret": "ct_test_secret"}
    assert calls == [{"location": "tml_test_juiced"}]

    # A live key is rejected before any Stripe SDK call.
    monkeypatch.setattr(main_module.stripe, "api_key", "sk_live_not_allowed")
    calls.clear()
    blocked = c.post("/api/v1/terminal/connection-token", headers=station)
    assert blocked.status_code == 503
    assert calls == []


def test_payment_intent_endpoint_is_station_scoped_before_stripe_call(client, monkeypatch):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    for machine_id, station_did in (
        ("machine-terminal-owner", "DID-TERMINAL-OWNER"),
        ("machine-terminal-other", "DID-TERMINAL-OTHER"),
    ):
        created = c.post("/api/v1/admin/machines", headers=admin, json={
            "id": machine_id, "name": machine_id, "station_did": station_did,
        })
        assert created.status_code == 200
    rental = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-terminal-other", "machine_id": "machine-terminal-other",
        "station_did": "DID-TERMINAL-OTHER", "amount_minor": 600,
        "duration_minutes": 30,
    })
    assert rental.status_code == 200
    owner = station_device_headers(c, admin, "machine-terminal-owner")

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.PaymentIntent,
        "create",
        lambda **kwargs: (calls.append(kwargs) or SimpleNamespace(
            id="pi_should_not_be_created", client_secret="pi_should_not_be_created_secret"
        )),
    )
    response = c.post(
        "/api/v1/rentals/rental-terminal-other/payment-intent",
        headers=owner,
    )
    assert response.status_code == 404
    assert calls == []


def test_payment_intent_creation_uses_server_rental_amount_and_idempotency(client, monkeypatch):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    created = c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-terminal-create", "name": "Terminal Create Station",
        "station_did": "DID-TERMINAL-CREATE",
    })
    assert created.status_code == 200
    rental = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-terminal-create", "machine_id": "machine-terminal-create",
        "station_did": "DID-TERMINAL-CREATE", "amount_minor": 900,
        "duration_minutes": 60,
    })
    assert rental.status_code == 200
    station = station_device_headers(c, admin, "machine-terminal-create")

    monkeypatch.setattr(main_module.stripe, "api_key", "sk_test_juiced")
    calls = []
    monkeypatch.setattr(
        main_module.stripe.PaymentIntent,
        "create",
        lambda **kwargs: (calls.append(kwargs) or SimpleNamespace(
            id="pi_terminal_create", client_secret="pi_terminal_create_secret"
        )),
    )
    response = c.post(
        "/api/v1/rentals/rental-terminal-create/payment-intent",
        headers=station,
    )
    assert response.status_code == 200
    assert response.json() == {
        "client_secret": "pi_terminal_create_secret",
        "amount_minor": 900,
        "currency": "usd",
        "payment_intent_id": "pi_terminal_create",
    }
    assert calls == [{
        "amount": 900,
        "currency": "usd",
        "payment_method_types": ["card_present"],
        "capture_method": "automatic",
        "metadata": {
            "rental_id": "rental-terminal-create",
            "machine_id": "machine-terminal-create",
            "station_did": "DID-TERMINAL-CREATE",
        },
        "idempotency_key": "juiced-rental-rental-terminal-create",
    }]


def test_successful_test_webhook_cannot_queue_hardware_while_release_gate_is_off(client, monkeypatch):
    c, sessions = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    created = c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-terminal-gate", "name": "Terminal Gate Station",
        "station_did": "DID-TERMINAL-GATE",
    })
    assert created.status_code == 200
    rental = c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-terminal-gate", "machine_id": "machine-terminal-gate",
        "station_did": "DID-TERMINAL-GATE", "amount_minor": 600,
        "duration_minutes": 30,
    })
    assert rental.status_code == 200
    db = sessions()
    saved = db.get(Rental, "rental-terminal-gate")
    saved.payment_intent_id = "pi_terminal_gate"
    db.commit()
    db.close()

    monkeypatch.setenv("JUICED_HARDWARE_RELEASE_ENABLED", "false")
    monkeypatch.setenv("JUICED_LOCAL_HARDWARE_ENABLED", "false")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test")
    event = SimpleNamespace(
        id="evt_terminal_gate",
        type="payment_intent.succeeded",
        livemode=False,
        data=SimpleNamespace(object=SimpleNamespace(
            id="pi_terminal_gate",
            amount=600,
            currency="usd",
            metadata={
                "rental_id": "rental-terminal-gate",
                "machine_id": "machine-terminal-gate",
                "station_did": "DID-TERMINAL-GATE",
            },
        )),
    )
    monkeypatch.setattr(
        main_module.stripe.Webhook,
        "construct_event",
        lambda payload, signature, secret: event,
    )
    response = c.post(
        "/api/v1/stripe/webhook",
        content=b"{}",
        headers={"Stripe-Signature": "test-signature"},
    )
    assert response.status_code == 200
    assert response.json()["device_dispatch_queued"] is False

    db = sessions()
    saved = db.get(Rental, "rental-terminal-gate")
    assert saved.payment_status == "succeeded"
    assert saved.status == "paid_waiting_for_dispense"
    assert saved.dispense_requested_at is None
    assert db.query(DeviceCommand).filter_by(rental_id=saved.id).count() == 0
    db.close()


@pytest.mark.parametrize("station_metadata", [{"station_did": "DID-SOMEONE-ELSE"}, {}])
def test_webhook_with_wrong_station_metadata_is_rejected_without_side_effects(
        client, monkeypatch, station_metadata):
    c, sessions = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    assert c.post("/api/v1/admin/machines", headers=admin, json={
        "id": "machine-webhook-station", "name": "Webhook Station",
        "station_did": "DID-WEBHOOK-STATION",
    }).status_code == 200
    assert c.post("/api/v1/admin/rentals", headers=admin, json={
        "id": "rental-webhook-station", "machine_id": "machine-webhook-station",
        "station_did": "DID-WEBHOOK-STATION", "amount_minor": 600, "duration_minutes": 30,
    }).status_code == 200
    db = sessions()
    db.get(Rental, "rental-webhook-station").payment_intent_id = "pi_webhook_station"
    db.commit()
    db.close()

    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test")
    event = SimpleNamespace(
        id="evt_webhook_station", type="payment_intent.succeeded", livemode=False,
        data=SimpleNamespace(object=SimpleNamespace(
            id="pi_webhook_station", amount=600, currency="usd",
            metadata={"rental_id": "rental-webhook-station",
                      "machine_id": "machine-webhook-station", **station_metadata},
        )),
    )
    monkeypatch.setattr(main_module.stripe.Webhook, "construct_event",
                        lambda payload, signature, secret: event)
    response = c.post("/api/v1/stripe/webhook", content=b"{}",
                      headers={"Stripe-Signature": "test-signature"})
    assert response.status_code == 400

    db = sessions()
    saved = db.get(Rental, "rental-webhook-station")
    assert saved.payment_status == "unpaid"
    assert db.query(DeviceCommand).filter_by(rental_id=saved.id).count() == 0
    db.close()


def test_request_logs_name_the_route_and_never_the_resource_id(client, caplog):
    import logging

    c, _ = client
    caplog.set_level(logging.INFO, logger="juiced.request")
    c.get("/api/v1/rentals/rental-private-identifier")
    c.get("/no-such-page/private-path-segment")
    lines = [item.message for item in caplog.records if item.name == "juiced.request"]
    assert len(lines) == 2
    assert '"route":"/api/v1/rentals/{rental_id}"' in lines[0]
    assert '"route":"unmatched"' in lines[1]
    assert not any("private" in line for line in lines)


def test_unhandled_error_log_omits_exception_text(client, caplog, monkeypatch):
    import logging
    from fastapi.testclient import TestClient

    def explode():
        raise RuntimeError("private-exception-detail")

    monkeypatch.setattr(main_module, "list_rental_plans", explode)
    caplog.set_level(logging.INFO, logger="juiced.request")
    response = TestClient(main_module.app, raise_server_exceptions=False).get("/api/v1/rental-plans")
    assert response.status_code == 500
    assert "private-exception-detail" not in response.text
    records = [item for item in caplog.records if item.name == "juiced.request"]
    assert len(records) == 1
    assert '"error_class":"unhandled_exception"' in records[0].message
    assert records[0].exc_info is None
    assert "private-exception-detail" not in records[0].getMessage()


def test_admin_operations_status_reports_stale_stations_and_old_rental_mismatches_read_only(client, monkeypatch):
    from datetime import timedelta

    c, sessions = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    monkeypatch.setenv("JUICED_HEARTBEAT_TIMEOUT_SECONDS", "30")
    monkeypatch.setenv("JUICED_STALE_HEARTBEAT_MULTIPLIER", "2")
    monkeypatch.setenv("JUICED_UNRESOLVED_RENTAL_ALERT_SECONDS", "60")

    now = main_module.utcnow()
    db = sessions()
    db.add_all([
        main_module.Machine(id="ops-online", name="Online", station_did="DID-OPS-ONLINE", last_heartbeat_at=now - timedelta(seconds=5)),
        main_module.Machine(id="ops-late", name="Late", station_did="DID-OPS-LATE", last_heartbeat_at=now - timedelta(seconds=45)),
        main_module.Machine(id="ops-stale", name="Stale", station_did="DID-OPS-STALE", last_heartbeat_at=now - timedelta(seconds=90)),
        main_module.Machine(id="ops-never", name="Never", station_did="DID-OPS-NEVER"),
        main_module.Machine(id="ops-unassigned", name="Unassigned", station_did=None),
    ])
    db.add_all([
        Rental(id="ops-old-mismatch", machine_id="ops-stale", station_did="DID-OPS-STALE",
            amount_minor=600, duration_minutes=30, status="paid_waiting_for_dispense",
            payment_status="succeeded", created_at=now - timedelta(minutes=10)),
        Rental(id="ops-recent-mismatch", machine_id="ops-late", station_did="DID-OPS-LATE",
            amount_minor=600, duration_minutes=30, status="dispensed_waiting_for_payment",
            payment_status="unpaid", created_at=now - timedelta(seconds=20)),
    ])
    db.commit()
    before_machines = db.query(main_module.Machine).count()
    before_rentals = db.query(Rental).count()
    db.close()

    unauthorized = c.get("/api/v1/admin/operations/status")
    assert unauthorized.status_code == 401

    response = c.get("/api/v1/admin/operations/status", headers=admin)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["api"] == "responding"
    assert body["database"] == "connected"
    assert body["stations"] == {
        "registered": 4, "online": 1, "late": 1, "stale": 1, "never_seen": 1
    }
    assert body["unresolved_rentals_over_threshold"] == 1
    assert body["thresholds"] == {
        "heartbeat_timeout_seconds": 30,
        "stale_heartbeat_multiplier": 2,
        "unresolved_rental_age_seconds": 60,
    }
    assert {item["code"]: item["severity"] for item in body["alerts"]} == {
        "station_heartbeat_stale": "warning",
        "rental_payment_dispense_mismatch": "critical",
    }
    assert body["physical_station_health_verified"] is False
    assert body["hardware_release_enabled"] is False

    db = sessions()
    assert db.query(main_module.Machine).count() == before_machines
    assert db.query(Rental).count() == before_rentals
    assert db.get(main_module.Machine, "ops-stale").last_heartbeat_at is not None
    assert db.get(Rental, "ops-old-mismatch").status == "paid_waiting_for_dispense"
    db.close()


def test_admin_operations_status_uses_configured_thresholds_and_omits_station_identifiers(client, monkeypatch):
    c, sessions = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    monkeypatch.setenv("JUICED_HEARTBEAT_TIMEOUT_SECONDS", "120")
    monkeypatch.setenv("JUICED_STALE_HEARTBEAT_MULTIPLIER", "3")
    monkeypatch.setenv("JUICED_UNRESOLVED_RENTAL_ALERT_SECONDS", "900")
    db = sessions()
    db.add(main_module.Machine(
        id="ops-private-machine", name="Private Venue", station_did="PRIVATE-STATION-DID"
    ))
    db.commit()
    db.close()

    response = c.get("/api/v1/admin/operations/status", headers=admin)
    assert response.status_code == 200
    body = response.json()
    assert body["thresholds"]["heartbeat_timeout_seconds"] == 120
    assert body["thresholds"]["stale_heartbeat_multiplier"] == 3
    assert body["thresholds"]["unresolved_rental_age_seconds"] == 900
    serialized = response.text
    assert "PRIVATE-STATION-DID" not in serialized
    assert "Private Venue" not in serialized

def test_admin_operations_status_falls_back_for_malformed_and_empty_thresholds(client, monkeypatch):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    monkeypatch.setenv("JUICED_HEARTBEAT_TIMEOUT_SECONDS", "30s")
    monkeypatch.setenv("JUICED_STALE_HEARTBEAT_MULTIPLIER", "")
    monkeypatch.setenv("JUICED_UNRESOLVED_RENTAL_ALERT_SECONDS", "not-a-number")

    response = c.get("/api/v1/admin/operations/status", headers=admin)
    assert response.status_code == 200, response.text
    assert response.json()["thresholds"] == {
        "heartbeat_timeout_seconds": 90,
        "stale_heartbeat_multiplier": 2,
        "unresolved_rental_age_seconds": 300,
    }


def test_admin_operations_status_clamps_thresholds_to_safe_bounds(client, monkeypatch):
    c, _ = client
    admin = {"Authorization": "Bearer test-admin-token-0123456789-abcdefghijklmnop"}
    monkeypatch.setenv("JUICED_HEARTBEAT_TIMEOUT_SECONDS", "-1")
    monkeypatch.setenv("JUICED_STALE_HEARTBEAT_MULTIPLIER", "999999")
    monkeypatch.setenv("JUICED_UNRESOLVED_RENTAL_ALERT_SECONDS", "999999999")

    response = c.get("/api/v1/admin/operations/status", headers=admin)
    assert response.status_code == 200, response.text
    assert response.json()["thresholds"] == {
        "heartbeat_timeout_seconds": 15,
        "stale_heartbeat_multiplier": 10,
        "unresolved_rental_age_seconds": 86400,
    }
