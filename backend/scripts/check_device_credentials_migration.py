#!/usr/bin/env python3
"""Read-only preflight for the per-station device credential migration.

Run after applying migrations 0002 through 0007 and before deploying code that
uses station-bound credentials. The script never changes the database and
never prints the connection URL or credential values.
"""
from __future__ import annotations

import os
import sys

from sqlalchemy import create_engine, inspect


REQUIRED_COLUMNS = {
    "id",
    "machine_id",
    "token_hash",
    "label",
    "created_by",
    "created_at",
    "last_used_at",
    "expires_at",
    "revoked_at",
}


def main() -> int:
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        print("FAIL: DATABASE_URL is not configured.", file=sys.stderr)
        return 2

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        if "machines" not in tables:
            print("FAIL: required table 'machines' is missing.", file=sys.stderr)
            return 1
        if "device_credentials" not in tables:
            print(
                "FAIL: device_credentials is missing; apply migration "
                "0006_device_credentials.sql before deploying station auth.",
                file=sys.stderr,
            )
            return 1

        columns = {column["name"] for column in inspector.get_columns("device_credentials")}
        missing_columns = sorted(REQUIRED_COLUMNS - columns)
        if missing_columns:
            print(f"FAIL: device_credentials is missing columns: {', '.join(missing_columns)}", file=sys.stderr)
            return 1

        unique_constraints = inspector.get_unique_constraints("device_credentials")
        unique_indexes = inspector.get_indexes("device_credentials")
        token_hash_is_unique = any(
            constraint.get("column_names") == ["token_hash"]
            for constraint in unique_constraints
        ) or any(
            index.get("column_names") == ["token_hash"] and index.get("unique")
            for index in unique_indexes
        )
        # SQLAlchemy's SQLite inspector omits unnamed column-level UNIQUE
        # constraints from get_unique_constraints()/get_indexes(). Confirm those
        # constraints through SQLite's read-only index metadata as well.
        if not token_hash_is_unique and engine.dialect.name == "sqlite":
            with engine.connect() as connection:
                unique_index_names = connection.exec_driver_sql(
                    'SELECT name FROM pragma_index_list("device_credentials") WHERE "unique" = 1'
                ).scalars().all()
                for index_name in unique_index_names:
                    indexed_columns = connection.exec_driver_sql(
                        "SELECT name FROM pragma_index_info(?)", (index_name,)
                    ).scalars().all()
                    if indexed_columns == ["token_hash"]:
                        token_hash_is_unique = True
                        break
        if not token_hash_is_unique:
            print("FAIL: device_credentials.token_hash is not uniquely constrained.", file=sys.stderr)
            return 1

        foreign_keys = inspector.get_foreign_keys("device_credentials")
        machine_fk_exists = any(
            fk.get("constrained_columns") == ["machine_id"]
            and fk.get("referred_table") == "machines"
            and fk.get("referred_columns") == ["id"]
            for fk in foreign_keys
        )
        if not machine_fk_exists:
            print("FAIL: device_credentials.machine_id must reference machines.id.", file=sys.stderr)
            return 1

        indexes = {index.get("name") for index in inspector.get_indexes("device_credentials")}
        if "ix_device_credentials_machine_id" not in indexes:
            print("FAIL: ix_device_credentials_machine_id is missing.", file=sys.stderr)
            return 1

        print("PASS: device_credentials schema, token uniqueness, machine foreign key, and machine lookup index verified.")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
