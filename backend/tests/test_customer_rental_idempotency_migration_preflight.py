import pytest
from sqlalchemy import create_engine, text

from scripts.check_customer_rental_idempotency_migration import schema_problems


def test_preflight_rejects_missing_customer_rental_idempotency_table():
    engine = create_engine("sqlite://")
    try:
        problems = schema_problems(engine)
        assert problems == ["missing required table: customer_rental_requests"]
    finally:
        engine.dispose()


def test_preflight_accepts_customer_rental_table_and_station_key_uniqueness():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.execute(text("""
                CREATE TABLE customer_rental_requests (
                    id INTEGER PRIMARY KEY,
                    station_did VARCHAR(120) NOT NULL,
                    idempotency_key VARCHAR(120) NOT NULL,
                    request_fingerprint VARCHAR(64) NOT NULL,
                    rental_id VARCHAR(80) NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    CONSTRAINT uq_customer_rental_station_key
                        UNIQUE (station_did, idempotency_key)
                )
            """))
            connection.execute(text(
                "CREATE INDEX ix_customer_rental_requests_station_did "
                "ON customer_rental_requests (station_did)"
            ))
            connection.execute(text(
                "CREATE INDEX ix_customer_rental_requests_rental_id "
                "ON customer_rental_requests (rental_id)"
            ))
        assert schema_problems(engine) == []
    finally:
        engine.dispose()


def test_preflight_rejects_missing_station_scoped_unique_constraint():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.execute(text("""
                CREATE TABLE customer_rental_requests (
                    id INTEGER PRIMARY KEY,
                    station_did VARCHAR(120) NOT NULL,
                    idempotency_key VARCHAR(120) NOT NULL,
                    request_fingerprint VARCHAR(64) NOT NULL,
                    rental_id VARCHAR(80) NOT NULL,
                    created_at TIMESTAMP NOT NULL
                )
            """))
            connection.execute(text(
                "CREATE INDEX ix_customer_rental_requests_station_did "
                "ON customer_rental_requests (station_did)"
            ))
            connection.execute(text(
                "CREATE INDEX ix_customer_rental_requests_rental_id "
                "ON customer_rental_requests (rental_id)"
            ))
        problems = schema_problems(engine)
        assert "missing unique constraint/index on (station_did, idempotency_key)" in problems
    finally:
        engine.dispose()


def test_preflight_rejects_missing_lookup_index():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            connection.execute(text("""
                CREATE TABLE customer_rental_requests (
                    id INTEGER PRIMARY KEY,
                    station_did VARCHAR(120) NOT NULL,
                    idempotency_key VARCHAR(120) NOT NULL,
                    request_fingerprint VARCHAR(64) NOT NULL,
                    rental_id VARCHAR(80) NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    CONSTRAINT uq_customer_rental_station_key
                        UNIQUE (station_did, idempotency_key)
                )
            """))
            connection.execute(text(
                "CREATE INDEX ix_customer_rental_requests_station_did "
                "ON customer_rental_requests (station_did)"
            ))
        problems = schema_problems(engine)
        assert any("ix_customer_rental_requests_rental_id" in item for item in problems)
    finally:
        engine.dispose()
