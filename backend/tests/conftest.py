import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    """Isolated FastAPI/SQLite client shared by focused regression modules."""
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

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as test_client:
            yield test_client, testing_session
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
