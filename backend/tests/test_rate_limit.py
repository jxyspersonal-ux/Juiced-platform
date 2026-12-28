import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models import Base, RateLimitBucket
from app.rate_limit import client_ip, enforce_public_rental_limit
from starlette.requests import Request


def request(peer="198.51.100.20", forwarded="203.0.113.9"):
    headers = []
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode()))
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "POST", "scheme": "http", "path": "/api/v1/rentals/quote",
        "raw_path": b"/api/v1/rentals/quote", "query_string": b"",
        "headers": headers, "client": (peer, 12345), "server": ("test", 80),
    }
    return Request(scope)


def test_untrusted_forwarded_header_cannot_spoof_client_identity(monkeypatch):
    monkeypatch.delenv("JUICED_TRUSTED_PROXY_CIDRS", raising=False)
    assert client_ip(request(peer="198.51.100.20", forwarded="203.0.113.99")) == "198.51.100.20"


def test_forwarded_chain_is_used_only_behind_explicitly_trusted_proxy(monkeypatch):
    monkeypatch.setenv("JUICED_TRUSTED_PROXY_CIDRS", "127.0.0.1/32,10.0.0.0/8")
    req = request(peer="127.0.0.1", forwarded="198.51.100.10, 10.1.2.3")
    assert client_ip(req) == "198.51.100.10"


def test_forwarded_header_from_trusted_proxy_must_be_valid(monkeypatch):
    monkeypatch.setenv("JUICED_TRUSTED_PROXY_CIDRS", "127.0.0.1/32")
    with pytest.raises(HTTPException) as error:
        client_ip(request(peer="127.0.0.1", forwarded="attacker-value"))
    assert error.value.status_code == 400


def make_database(path):
    engine = create_engine(f"sqlite:///{path}", connect_args={"timeout": 30, "check_same_thread": False})
    RateLimitBucket.__table__.create(engine, checkfirst=True)
    return engine, sessionmaker(bind=engine, expire_on_commit=False)


def configure(monkeypatch, **values):
    monkeypatch.setenv("JUICED_RATE_LIMIT_HMAC_SECRET", "unit-test-secret-with-at-least-32-characters")
    monkeypatch.setenv("JUICED_RATE_LIMIT_WINDOW_SECONDS", "60")
    monkeypatch.setenv("JUICED_QUOTE_CLIENT_LIMIT", "2")
    monkeypatch.setenv("JUICED_QUOTE_MACHINE_LIMIT", "20")
    monkeypatch.setenv("JUICED_RENTAL_CLIENT_LIMIT", "2")
    monkeypatch.setenv("JUICED_RENTAL_MACHINE_LIMIT", "20")
    for key, value in values.items():
        monkeypatch.setenv(key, str(value))


def test_client_limit_returns_stable_429_and_retry_after(tmp_path, monkeypatch):
    configure(monkeypatch, JUICED_QUOTE_CLIENT_LIMIT=2)
    engine, sessions = make_database(tmp_path / "limits.sqlite")
    try:
        for _ in range(2):
            with sessions() as db:
                enforce_public_rental_limit(request(), db, endpoint="quote", machine_id="machine-a")
        with sessions() as db:
            with pytest.raises(HTTPException) as error:
                enforce_public_rental_limit(request(), db, endpoint="quote", machine_id="machine-a")
        assert error.value.status_code == 429
        assert error.value.headers["Retry-After"].isdigit()
        assert error.value.detail["error"] == "rate_limit_exceeded"
    finally:
        engine.dispose()


def test_machine_limit_is_shared_across_distinct_clients(tmp_path, monkeypatch):
    configure(monkeypatch, JUICED_QUOTE_CLIENT_LIMIT=10, JUICED_QUOTE_MACHINE_LIMIT=1)
    engine, sessions = make_database(tmp_path / "machine.sqlite")
    try:
        with sessions() as db:
            enforce_public_rental_limit(request(peer="198.51.100.1"), db, endpoint="quote", machine_id="same-machine")
        with sessions() as db:
            with pytest.raises(HTTPException) as error:
                enforce_public_rental_limit(request(peer="198.51.100.2"), db, endpoint="quote", machine_id="same-machine")
        assert error.value.status_code == 429
    finally:
        engine.dispose()


def test_concurrent_bucket_increments_are_atomic(tmp_path, monkeypatch):
    configure(monkeypatch, JUICED_QUOTE_CLIENT_LIMIT=1000, JUICED_QUOTE_MACHINE_LIMIT=1000)
    engine, sessions = make_database(tmp_path / "concurrent.sqlite")
    def hit(_):
        with sessions() as db:
            enforce_public_rental_limit(request(), db, endpoint="quote", machine_id="machine-concurrent")
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(hit, range(40)))
        with sessions() as db:
            rows = db.scalars(select(RateLimitBucket)).all()
        assert len(rows) == 2
        assert all(row.hits == 40 for row in rows)
    finally:
        engine.dispose()
