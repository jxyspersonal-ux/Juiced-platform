from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "backend" / "scripts" / "check_device_credentials_migration.py"


def make_database(path: Path, *, credential_table: bool = True, unique_hash: bool = True,
                  machine_fk: bool = True, machine_index: bool = True) -> str:
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE machines (id TEXT PRIMARY KEY)")
        if credential_table:
            fk = ", FOREIGN KEY(machine_id) REFERENCES machines(id)" if machine_fk else ""
            unique = " UNIQUE" if unique_hash else ""
            connection.execute(
                "CREATE TABLE device_credentials ("
                "id TEXT PRIMARY KEY, machine_id TEXT NOT NULL, "
                f"token_hash TEXT NOT NULL{unique}, "
                "label TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL, "
                "last_used_at TEXT, expires_at TEXT, revoked_at TEXT"
                f"{fk})"
            )
            if machine_index:
                connection.execute(
                    "CREATE INDEX ix_device_credentials_machine_id "
                    "ON device_credentials(machine_id)"
                )
    return f"sqlite:///{path}"


def run_preflight(database_url: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_preflight_accepts_complete_device_credential_schema(tmp_path: Path) -> None:
    result = run_preflight(make_database(tmp_path / "complete.db"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS:" in result.stdout


def test_actual_0006_migration_applies_to_previous_schema_and_passes_preflight(tmp_path: Path) -> None:
    database = tmp_path / "previous-schema.db"
    migration = ROOT / "backend" / "migrations" / "0006_device_credentials.sql"
    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("CREATE TABLE machines (id VARCHAR(80) PRIMARY KEY)")
        connection.executescript(migration.read_text(encoding="utf-8"))
    result = run_preflight(f"sqlite:///{database}")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS:" in result.stdout


def test_preflight_rejects_missing_device_credentials_table(tmp_path: Path) -> None:
    result = run_preflight(
        make_database(tmp_path / "missing-table.db", credential_table=False)
    )
    assert result.returncode == 1
    assert "apply migration 0006" in result.stderr


def test_preflight_rejects_non_unique_token_hash(tmp_path: Path) -> None:
    result = run_preflight(
        make_database(tmp_path / "non-unique.db", unique_hash=False)
    )
    assert result.returncode == 1
    assert "token_hash is not uniquely constrained" in result.stderr


def test_preflight_rejects_missing_machine_foreign_key(tmp_path: Path) -> None:
    result = run_preflight(
        make_database(tmp_path / "missing-fk.db", machine_fk=False)
    )
    assert result.returncode == 1
    assert "must reference machines.id" in result.stderr


def test_preflight_rejects_missing_machine_lookup_index(tmp_path: Path) -> None:
    result = run_preflight(
        make_database(tmp_path / "missing-index.db", machine_index=False)
    )
    assert result.returncode == 1
    assert "ix_device_credentials_machine_id is missing" in result.stderr
