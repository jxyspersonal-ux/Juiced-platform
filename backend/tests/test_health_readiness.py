import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import app.main as main_module
from app.database import Base


class UnavailableEngine:
    def connect(self):
        raise RuntimeError("postgresql://private-user:private-password@private-host/private-db")


@pytest.fixture()
def client():
    with TestClient(main_module.app) as test_client:
        yield test_client


def test_liveness_stays_healthy_when_database_is_unavailable(client, monkeypatch):
    monkeypatch.setattr(main_module, "engine", UnavailableEngine())
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "service": "juiced-api",
        "version": "0.2.0",
    }


def test_readiness_fails_closed_without_database_and_does_not_leak_details(client, monkeypatch):
    monkeypatch.setattr(main_module, "engine", UnavailableEngine())
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {
        "ok": False,
        "service": "juiced-api",
        "checks": {"database": "unavailable", "schema": "not_checked"},
    }
    assert "private-password" not in response.text
    assert "private-host" not in response.text


def test_readiness_requires_all_operational_tables(client, monkeypatch):
    test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    try:
        monkeypatch.setattr(main_module, "engine", test_engine)
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json()["checks"] == {
            "database": "ok",
            "schema": "incomplete",
        }
    finally:
        test_engine.dispose()


def test_readiness_passes_when_database_and_required_schema_are_available(client, monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    try:
        Base.metadata.create_all(bind=test_engine)
        monkeypatch.setattr(main_module, "engine", test_engine)
        response = client.get("/health/ready")
        assert response.status_code == 200
        assert response.json() == {
            "ok": True,
            "service": "juiced-api",
            "checks": {"database": "ok", "schema": "ok"},
        }
    finally:
        test_engine.dispose()
