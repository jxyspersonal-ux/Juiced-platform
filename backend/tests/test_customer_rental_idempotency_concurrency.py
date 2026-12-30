from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import CustomerRentalRequest, DeviceCommand, Rental


ADMIN_TOKEN = "test-admin-token-0123456789-abcdefghijklmnop"


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    monkeypatch.setenv("JUICED_ADMIN_TOKEN", ADMIN_TOKEN)
    monkeypatch.setenv("JUICED_RATE_LIMIT_HMAC_SECRET", "test-rate-limit-hmac-secret-at-least-32-chars")
    monkeypatch.setenv(
        "JUICED_DEVICE_TOKEN",
        "test-device-token-0123456789-abcdefghijklmnop",
    )
    monkeypatch.setenv("JUICED_ALLOW_LEGACY_DEVICE_TOKEN", "false")

    database_path = tmp_path / "customer-rental-idempotency.sqlite3"
    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_pre_ping=True,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    current = {"engine": engine, "session_factory": session_factory}

    def override_db():
        db = current["session_factory"]()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app, client=("127.0.0.1", 12345)) as client:
            yield client, current, database_path
    finally:
        app.dependency_overrides.clear()
        current["engine"].dispose()


def provision_station(client, suffix):
    admin = {"Authorization": f"Bearer {ADMIN_TOKEN}"}
    machine_id = f"machine-idem-{suffix}"
    station_did = f"DID-IDEM-{suffix.upper()}"
    created = client.post(
        "/api/v1/admin/machines",
        headers=admin,
        json={"id": machine_id, "name": machine_id, "station_did": station_did},
    )
    assert created.status_code == 200, created.text

    provisioned = client.post(
        f"/api/v1/admin/machines/{machine_id}/device-credentials",
        headers=admin,
        json={"label": "idempotency integration test"},
    )
    assert provisioned.status_code == 200, provisioned.text
    device_headers = {
        "Authorization": "Bearer " + provisioned.json()["token"],
    }
    return machine_id, station_did, device_headers


def test_concurrent_duplicate_customer_rental_requests_create_exactly_one_rental(runtime):
    client, current, _ = runtime
    _, station_did, device_headers = provision_station(client, "concurrent")
    barrier = Barrier(2)
    idempotency_key = "same-concurrent-checkout-key"
    payloads = [
        {
            "id": "rental-concurrent-attempt-a",
            "plan_id": "1_hour",
            "slot_number": 2,
            "cable_type": 3,
        },
        {
            "id": "rental-concurrent-attempt-b",
            "plan_id": "1_hour",
            "slot_number": 2,
            "cable_type": 3,
        },
    ]

    def submit(payload):
        barrier.wait(timeout=10)
        return client.post(
            "/api/v1/device/rentals",
            headers={**device_headers, "Idempotency-Key": idempotency_key},
            json=payload,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(submit, payloads))

    assert [response.status_code for response in responses] == [200, 200], [
        response.text for response in responses
    ]
    rental_ids = {response.json()["id"] for response in responses}
    assert len(rental_ids) == 1

    db = current["session_factory"]()
    try:
        assert db.query(CustomerRentalRequest).filter_by(
            station_did=station_did, idempotency_key=idempotency_key
        ).count() == 1
        assert db.query(Rental).filter_by(station_did=station_did).count() == 1
    finally:
        db.close()



def test_customer_rental_idempotency_key_is_scoped_to_authenticated_station(runtime):
    client, current, _ = runtime
    _, station_a_did, station_a_headers = provision_station(client, "station-a")
    _, station_b_did, station_b_headers = provision_station(client, "station-b")
    shared_key = "same-checkout-key-across-stations"

    first = client.post(
        "/api/v1/device/rentals",
        headers={**station_a_headers, "Idempotency-Key": shared_key},
        json={
            "id": "rental-idem-station-a",
            "plan_id": "1_hour",
            "slot_number": 1,
            "cable_type": 3,
        },
    )
    second = client.post(
        "/api/v1/device/rentals",
        headers={**station_b_headers, "Idempotency-Key": shared_key},
        json={
            "id": "rental-idem-station-b",
            "plan_id": "1_hour",
            "slot_number": 2,
            "cable_type": 3,
        },
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["id"] == "rental-idem-station-a"
    assert second.json()["id"] == "rental-idem-station-b"
    assert first.json()["id"] != second.json()["id"]

    db = current["session_factory"]()
    try:
        assert db.query(CustomerRentalRequest).filter_by(
            station_did=station_a_did, idempotency_key=shared_key
        ).count() == 1
        assert db.query(CustomerRentalRequest).filter_by(
            station_did=station_b_did, idempotency_key=shared_key
        ).count() == 1
        assert db.query(Rental).filter_by(station_did=station_a_did).count() == 1
        assert db.query(Rental).filter_by(station_did=station_b_did).count() == 1

        for rental_id in ("rental-idem-station-a", "rental-idem-station-b"):
            rental = db.get(Rental, rental_id)
            assert rental is not None
            assert rental.payment_status == "unpaid"
            assert rental.payment_intent_id is None
            assert db.query(DeviceCommand).filter_by(rental_id=rental_id).count() == 0
    finally:
        db.close()


def test_customer_rental_idempotency_survives_database_engine_restart(runtime):
    client, current, database_path = runtime
    _, station_did, device_headers = provision_station(client, "restart")
    idempotency_key = "persisted-checkout-key"
    first = client.post(
        "/api/v1/device/rentals",
        headers={**device_headers, "Idempotency-Key": idempotency_key},
        json={
            "id": "rental-before-db-restart",
            "plan_id": "1_hour",
            "slot_number": 4,
            "cable_type": 3,
        },
    )
    assert first.status_code == 200, first.text
    original_rental_id = first.json()["id"]

    # Simulate the API process/database engine being recreated while retaining
    # only the durable SQLite database file and the caller's original key.
    current["engine"].dispose()
    restarted_engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={"check_same_thread": False, "timeout": 30},
        pool_pre_ping=True,
    )
    current["engine"] = restarted_engine
    current["session_factory"] = sessionmaker(
        bind=restarted_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    retry = client.post(
        "/api/v1/device/rentals",
        headers={**device_headers, "Idempotency-Key": idempotency_key},
        json={
            "id": "new-client-generated-id-after-restart",
            "plan_id": "1_hour",
            "slot_number": 4,
            "cable_type": 3,
        },
    )
    assert retry.status_code == 200, retry.text
    assert retry.json()["id"] == original_rental_id

    db = current["session_factory"]()
    try:
        assert db.query(CustomerRentalRequest).filter_by(
            station_did=station_did, idempotency_key=idempotency_key
        ).count() == 1
        assert db.query(Rental).filter_by(id=original_rental_id).count() == 1
        assert db.query(Rental).filter_by(
            id="new-client-generated-id-after-restart"
        ).count() == 0
    finally:
        db.close()
