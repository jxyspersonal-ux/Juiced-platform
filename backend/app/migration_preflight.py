"""Read-only preflight for the station-bound device credential migration.

Run from the backend directory before deploying code that depends on
migration 0006: python -m app.migration_preflight.
"""
from __future__ import annotations

import sys
from sqlalchemy import inspect

from .database import engine


REQUIRED_COLUMNS = {
    "id", "machine_id", "token_hash", "label", "created_by",
    "created_at", "last_used_at", "expires_at", "revoked_at",
}


def migration_0006_problems(connection) -> list[str]:
    """Return schema gaps; never creates or alters database objects."""
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    problems: list[str] = []

    if "machines" not in tables:
        return ["required table 'machines' is missing; apply prerequisite migrations first"]
    if "device_credentials" not in tables:
        return ["table 'device_credentials' is missing; apply migration 0006_device_credentials.sql"]

    columns = {column["name"] for column in inspector.get_columns("device_credentials")}
    missing_columns = sorted(REQUIRED_COLUMNS - columns)
    if missing_columns:
        problems.append("device_credentials is missing columns: " + ", ".join(missing_columns))

    primary_key = inspector.get_pk_constraint("device_credentials").get("constrained_columns") or []
    if primary_key != ["id"]:
        problems.append("device_credentials.id must be the primary key")

    unique_constraints = inspector.get_unique_constraints("device_credentials")
    unique_indexes = [index for index in inspector.get_indexes("device_credentials") if index.get("unique")]
    token_hash_is_unique = any(
        constraint.get("column_names") == ["token_hash"] for constraint in unique_constraints
    ) or any(index.get("column_names") == ["token_hash"] for index in unique_indexes)
    if not token_hash_is_unique:
        problems.append("device_credentials.token_hash must have a unique constraint or unique index")

    foreign_keys = inspector.get_foreign_keys("device_credentials")
    machine_fk_present = any(
        fk.get("constrained_columns") == ["machine_id"]
        and fk.get("referred_table") == "machines"
        and fk.get("referred_columns") == ["id"]
        for fk in foreign_keys
    )
    if not machine_fk_present:
        problems.append("device_credentials.machine_id must reference machines.id")

    indexes = {index["name"] for index in inspector.get_indexes("device_credentials")}
    for name in ("ix_device_credentials_machine_id", "ix_device_credentials_token_hash"):
        if name not in indexes:
            problems.append(f"required index '{name}' is missing")

    return problems


def main() -> int:
    try:
        with engine.connect() as connection:
            problems = migration_0006_problems(connection)
    except Exception as exc:
        print(f"Migration preflight could not inspect the configured database: {type(exc).__name__}")
        return 2

    if problems:
        print("MIGRATION PREFLIGHT FAILED")
        for problem in problems:
            print(f"- {problem}")
        print("No schema changes were made. Back up the database, apply the missing forward migration once, then rerun this check.")
        return 1

    print("MIGRATION PREFLIGHT PASSED: migration 0006 device credential schema is present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
