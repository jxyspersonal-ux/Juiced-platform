#!/usr/bin/env python3
"""Safe SQLite online backup, verification, and non-destructive restore helpers."""
import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

FORMAT_VERSION = 1

class BackupError(RuntimeError):
    pass

def _connect_readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=5.0)

def _integrity(path):
    try:
        with closing(_connect_readonly(path)) as db:
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise BackupError("SQLite integrity check failed.")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            tables = [r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )]
            return version, tables
    except (sqlite3.Error, OSError) as exc:
        raise BackupError("Database is unreadable or incomplete.") from exc

def _sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def _write_manifest(path, data):
    fd, temp = tempfile.mkstemp(prefix=".juiced-manifest-", dir=str(path.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, sort_keys=True, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        os.chmod(path, 0o600)
    except Exception:
        try: os.unlink(temp)
        except FileNotFoundError: pass
        raise

def backup_database(source, destination_dir, retain=30):
    source, destination = Path(source).resolve(), Path(destination_dir).resolve()
    if not source.is_file():
        raise BackupError("Source database does not exist.")
    if retain < 1:
        raise BackupError("Retention count must be at least one.")
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(destination, 0o700)
    if destination == source.parent or destination in source.parents:
        raise BackupError("Backup destination must be separate from the source database directory.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = "juiced-" + stamp + "-" + uuid.uuid4().hex[:8] + ".sqlite3"
    final = destination / name
    fd, temp_name = tempfile.mkstemp(prefix=".juiced-backup-", suffix=".sqlite3", dir=str(destination))
    os.close(fd)
    temp = Path(temp_name)
    try:
        os.chmod(temp, 0o600)
        with closing(_connect_readonly(source)) as src:
            with closing(sqlite3.connect(str(temp), timeout=5.0)) as dst:
                src.backup(dst, pages=256, sleep=0.05)
                dst.commit()
        version, tables = _integrity(temp)
        with temp.open("rb") as stream: os.fsync(stream.fileno())
        os.replace(temp, final)
        os.chmod(final, 0o600)
        manifest = {
            "format_version": FORMAT_VERSION,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "file": name,
            "size_bytes": final.stat().st_size,
            "sha256": _sha256(final),
            "sqlite_user_version": version,
            "tables": tables,
            "integrity_check": "ok",
        }
        _write_manifest(final.with_suffix(final.suffix + ".json"), manifest)
        prune_backups(destination, retain)
        return {"path": str(final), "manifest": manifest}
    except Exception:
        for path in (temp, final, final.with_suffix(final.suffix + ".json")):
            try: path.unlink()
            except FileNotFoundError: pass
        raise

def verify_backup(backup_path):
    path = Path(backup_path).resolve()
    manifest_path = path.with_suffix(path.suffix + ".json")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BackupError("Backup manifest is missing or invalid.") from exc
    if manifest.get("format_version") != FORMAT_VERSION or manifest.get("file") != path.name:
        raise BackupError("Backup manifest does not match this file or format.")
    if not path.is_file() or path.stat().st_size != manifest.get("size_bytes"):
        raise BackupError("Backup file is missing or its size does not match the manifest.")
    if _sha256(path) != manifest.get("sha256"):
        raise BackupError("Backup checksum does not match the manifest.")
    version, tables = _integrity(path)
    if version != manifest.get("sqlite_user_version") or tables != manifest.get("tables"):
        raise BackupError("Backup schema metadata does not match the manifest.")
    return manifest

def restore_to_new_path(backup_path, target_path):
    """Restore to a new path only; never replace an existing database."""
    source, target = Path(backup_path).resolve(), Path(target_path).resolve()
    verify_backup(source)
    if target.exists():
        raise BackupError("Restore target already exists; refusing to overwrite it.")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".juiced-restore-", suffix=".sqlite3", dir=str(target.parent))
    os.close(fd)
    temp = Path(temp_name)
    try:
        os.chmod(temp, 0o600)
        with closing(_connect_readonly(source)) as src:
            with closing(sqlite3.connect(str(temp), timeout=5.0)) as dst:
                src.backup(dst, pages=256, sleep=0.05)
                dst.commit()
        _integrity(temp)
        os.replace(temp, target)
        os.chmod(target, 0o600)
        return str(target)
    except Exception:
        try: temp.unlink()
        except FileNotFoundError: pass
        raise

def prune_backups(destination_dir, retain=30):
    if retain < 1:
        raise BackupError("Retention count must be at least one.")
    verified = []
    for path in Path(destination_dir).glob("juiced-*.sqlite3"):
        try:
            verify_backup(path)
            verified.append(path)
        except BackupError:
            continue
    verified.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    removed = []
    for path in verified[retain:]:
        path.unlink()
        path.with_suffix(path.suffix + ".json").unlink(missing_ok=True)
        removed.append(path.name)
    return removed

def validate_database_storage(db_path, persistent_dir, environment):
    """Require an explicitly configured persistent mount for production databases."""
    if str(environment or "").strip().lower() != "production":
        return True
    if not persistent_dir:
        raise BackupError("Production requires JUICED_PERSISTENT_DIR pointing to the mounted persistent disk.")
    root, database = Path(persistent_dir).resolve(), Path(db_path).resolve()
    if not root.is_dir():
        raise BackupError("JUICED_PERSISTENT_DIR must exist and be a mounted directory.")
    if not database.is_relative_to(root):
        raise BackupError("Production JUICED_DB must be located inside JUICED_PERSISTENT_DIR.")
    if not database.parent.is_dir():
        raise BackupError("Production database parent directory must already exist on persistent storage.")
    return True

def main():
    parser = argparse.ArgumentParser(description="JUICED SQLite backup and restore verification")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("backup")
    create.add_argument("--source", required=True)
    create.add_argument("--destination", required=True)
    create.add_argument("--retain", type=int, default=30)
    check = commands.add_parser("verify")
    check.add_argument("--backup", required=True)
    restore = commands.add_parser("restore-to")
    restore.add_argument("--backup", required=True)
    restore.add_argument("--target", required=True)
    args = parser.parse_args()
    try:
        if args.command == "backup":
            result = backup_database(args.source, args.destination, args.retain)
            print(json.dumps(result["manifest"], sort_keys=True))
        elif args.command == "verify":
            print(json.dumps(verify_backup(args.backup), sort_keys=True))
        else:
            print(json.dumps({"restored_to": restore_to_new_path(args.backup, args.target)}))
    except BackupError as exc:
        parser.exit(2, "Backup operation failed: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
