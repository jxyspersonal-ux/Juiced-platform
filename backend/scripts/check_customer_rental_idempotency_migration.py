#!/usr/bin/env python3
"""Read-only preflight for the customer-rental idempotency migration (0007)."""
import os
import sys

from sqlalchemy import create_engine, inspect

TABLE = "customer_rental_requests"
REQUIRED_COLUMNS = {
    "id",
    "station_did",
    "idempotency_key",
    "request_fingerprint",
    "rental_id",
    "created_at",
}
REQUIRED_NOT_NULL_COLUMNS = REQUIRED_COLUMNS - {"id"}
REQUIRED_PRIMARY_KEY_COLUMNS = {"id"}
REQUIRED_UNIQUE_COLUMNS = {"station_did", "idempotency_key"}
REQUIRED_INDEXES = {
    "ix_customer_rental_requests_station_did": {"station_did"},
    "ix_customer_rental_requests_rental_id": {"rental_id"},
}


def schema_problems(bind):
    """Return schema gaps without creating or mutating database objects."""
    inspector = inspect(bind)
    if not inspector.has_table(TABLE):
        return [f"missing required table: {TABLE}"]

    problems = []
    column_metadata = {
        column["name"]: column for column in inspector.get_columns(TABLE)
    }
    missing_columns = sorted(REQUIRED_COLUMNS - column_metadata.keys())
    if missing_columns:
        problems.append("missing required columns: " + ", ".join(missing_columns))

    nullable_columns = sorted(
        name
        for name in REQUIRED_NOT_NULL_COLUMNS.intersection(column_metadata)
        if column_metadata[name].get("nullable", True)
    )
    if nullable_columns:
        problems.append(
            "required columns must be NOT NULL: " + ", ".join(nullable_columns)
        )

    primary_key = inspector.get_pk_constraint(TABLE)
    primary_key_columns = set(primary_key.get("constrained_columns") or [])
    if primary_key_columns != REQUIRED_PRIMARY_KEY_COLUMNS:
        problems.append("primary key must be on id")

    unique_constraints = inspector.get_unique_constraints(TABLE)
    has_station_key_constraint = any(
        set(item.get("column_names") or []) == REQUIRED_UNIQUE_COLUMNS
        for item in unique_constraints
    )
    # Some dialects expose unique constraints as unique indexes. Accept the
    # equivalent database-enforced uniqueness, but never a non-unique index.
    if not has_station_key_constraint:
        unique_indexes = inspector.get_indexes(TABLE)
        has_station_key_constraint = any(
            item.get("unique") is True
            and set(item.get("column_names") or []) == REQUIRED_UNIQUE_COLUMNS
            for item in unique_indexes
        )
    if not has_station_key_constraint:
        problems.append(
            "missing unique constraint/index on (station_did, idempotency_key)"
        )

    indexes = {
        item["name"]: item
        for item in inspector.get_indexes(TABLE)
        if item.get("name")
    }
    for index_name, expected_columns in REQUIRED_INDEXES.items():
        index = indexes.get(index_name)
        if index is None:
            problems.append("missing lookup index: " + index_name)
            continue
        actual_columns = set(index.get("column_names") or [])
        if actual_columns != expected_columns:
            expected = ", ".join(sorted(expected_columns))
            actual = ", ".join(sorted(actual_columns)) or "<unknown>"
            problems.append(
                f"lookup index {index_name} must index ({expected}); found ({actual})"
            )
    return problems


def main():
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        print("NOT READY: DATABASE_URL is not configured", file=sys.stderr)
        return 2

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        problems = schema_problems(engine)
        if problems:
            for problem in problems:
                print(f"NOT READY: {problem}", file=sys.stderr)
            return 1
        print("READY: customer-rental idempotency schema is present")
        return 0
    except Exception:
        # Do not print connection strings or provider exception details.
        print("NOT READY: customer-rental schema inspection failed", file=sys.stderr)
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
