import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import StaticPool

from app.migration_preflight import migration_0006_problems
from app.database import Base
from app import models  # noqa: F401 - register the complete ORM metadata


@pytest.fixture()
def engine():
    value = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    with value.begin() as connection:
        connection.execute(text("CREATE TABLE machines (id VARCHAR(80) PRIMARY KEY)"))
    yield value
    value.dispose()


def create_credential_table(connection, unique_token=True, machine_target="machines"):
    unique = " UNIQUE" if unique_token else ""
    connection.execute(text(f"""
        CREATE TABLE device_credentials (
            id VARCHAR(80) PRIMARY KEY,
            machine_id VARCHAR(80) NOT NULL REFERENCES {machine_target}(id),
            token_hash VARCHAR(64) NOT NULL{unique},
            label VARCHAR(120),
            created_by VARCHAR(120) NOT NULL DEFAULT 'admin',
            created_at TIMESTAMP NOT NULL,
            last_used_at TIMESTAMP,
            expires_at TIMESTAMP,
            revoked_at TIMESTAMP
        )
    """))
    connection.execute(text(
        "CREATE INDEX ix_device_credentials_machine_id ON device_credentials (machine_id)"
    ))
    connection.execute(text(
        "CREATE INDEX ix_device_credentials_token_hash ON device_credentials (token_hash)"
    ))


def test_missing_migration_0006_is_reported_without_mutating_schema(engine):
    with engine.connect() as connection:
        problems = migration_0006_problems(connection)
        tables_after = set(inspect(connection).get_table_names())
    assert any("apply migration 0006_device_credentials.sql" in problem for problem in problems)
    assert tables_after == {"machines"}


def test_complete_device_credential_schema_passes_preflight(engine):
    with engine.begin() as connection:
        create_credential_table(connection)
    with engine.connect() as connection:
        assert migration_0006_problems(connection) == []


def test_actual_migration_0006_sql_upgrades_previous_schema(engine):
    from pathlib import Path

    migration = Path(__file__).resolve().parents[1] / "migrations" / "0006_device_credentials.sql"
    sql = migration.read_text(encoding="utf-8")
    with engine.begin() as connection:
        for statement in sql.split(";"):
            if statement.strip():
                connection.exec_driver_sql(statement)
    with engine.connect() as connection:
        assert migration_0006_problems(connection) == []


def test_fresh_orm_schema_matches_migration_0006_contract(engine):
    Base.metadata.create_all(bind=engine)
    with engine.connect() as connection:
        assert migration_0006_problems(connection) == []


def test_missing_unique_token_hash_constraint_is_rejected(engine):
    with engine.begin() as connection:
        create_credential_table(connection, unique_token=False)
    with engine.connect() as connection:
        problems = migration_0006_problems(connection)
    assert any("token_hash must have a unique" in problem for problem in problems)


def test_wrong_machine_foreign_key_is_rejected(engine):
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE other_machines (id VARCHAR(80) PRIMARY KEY)"))
        create_credential_table(connection, machine_target="other_machines")
    with engine.connect() as connection:
        problems = migration_0006_problems(connection)
    assert any("must reference machines.id" in problem for problem in problems)
