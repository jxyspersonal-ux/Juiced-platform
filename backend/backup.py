"""Safe SQLite online backup and non-destructive restore validation."""
import argparse, hashlib, json, os, re, sqlite3, sys, uuid
from datetime import datetime, timezone
from pathlib import Path

def _ro(path):
    path=Path(path).expanduser().resolve()
    if not path.is_file(): raise FileNotFoundError(f"Database does not exist: {path}")
    return sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)

def _sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""): h.update(block)
    return h.hexdigest()

def verify(path):
    db=_ro(path)
    try:
        integrity=[r[0] for r in db.execute("PRAGMA integrity_check")]
        fk=list(db.execute("PRAGMA foreign_key_check"))
        if integrity != ["ok"]: raise ValueError("SQLite integrity_check failed")
        if fk: raise ValueError("SQLite foreign_key_check failed")
        return {"integrity":"ok","foreign_key_errors":0,
                "user_version":db.execute("PRAGMA user_version").fetchone()[0],
                "table_count":db.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]}
    finally: db.close()

def create_backup(source, destination, retention=14):
    source=Path(source).expanduser().resolve(); dest=Path(destination).expanduser().resolve()
    if retention < 1: raise ValueError("retention must be at least 1")
    if not source.is_file(): raise FileNotFoundError(f"Database does not exist: {source}")
    if source == dest or source.is_relative_to(dest): raise ValueError("Destination must not contain source database")
    dest.mkdir(parents=True,exist_ok=True,mode=0o700)
    try: os.chmod(dest,0o700)
    except OSError: pass
    stem="juiced-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8]
    final=dest/(stem+".sqlite3"); meta=dest/(stem+".json")
    temp=dest/(stem+".sqlite3.tmp"); temp_meta=dest/(stem+".json.tmp")
    src=None; out=None
    try:
        # Include the online copy itself in the cleanup scope. A failed SQLite
        # backup must not leave a partial .tmp file that looks like an artifact.
        src=_ro(source)
        out=sqlite3.connect(temp)
        src.backup(out,pages=256,sleep=0.05)
        out.commit()
        out.close(); out=None
        src.close(); src=None

        checks=verify(temp); size=temp.stat().st_size; checksum=_sha(temp)
        os.chmod(temp,0o600); os.replace(temp,final)
        data={"created_at":datetime.now(timezone.utc).isoformat(),"source_database_name":source.name,
              "backup_file":final.name,"size_bytes":size,"sha256":checksum,**checks}
        temp_meta.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        os.chmod(temp_meta,0o600); os.replace(temp_meta,meta)
    except Exception:
        if out is not None:
            out.close()
        if src is not None:
            src.close()
        temp.unlink(missing_ok=True); temp_meta.unlink(missing_ok=True); final.unlink(missing_ok=True); meta.unlink(missing_ok=True)
        raise

    # Retain only files created by this tool with an exact generated name and
    # a matching, valid manifest. Never delete arbitrary operator-managed files
    # merely because their names share the "juiced-" prefix.
    generated_name=re.compile(r"juiced-\d{8}T\d{6}Z-[0-9a-f]{8}\.sqlite3\Z")
    owned=[]
    for candidate in dest.iterdir():
        if not candidate.is_file() or not generated_name.fullmatch(candidate.name):
            continue
        try:
            verify_backup_manifest(candidate)
        except (OSError, ValueError, sqlite3.DatabaseError):
            continue
        owned.append(candidate)
    for stale in sorted(owned,key=lambda p:p.stat().st_mtime,reverse=True)[retention:]:
        stale.unlink(missing_ok=True)
        stale.with_suffix(".json").unlink(missing_ok=True)
    return final,meta

def verify_backup_manifest(backup):
    """Require the tool's sidecar and verify its checksum and schema metadata."""
    backup=Path(backup).expanduser().resolve()
    manifest_path=backup.with_suffix(".json")
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Backup manifest is missing: {manifest_path}")
    try:
        manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Backup manifest is unreadable or invalid JSON") from exc
    if manifest.get("backup_file") != backup.name:
        raise ValueError("Backup manifest filename does not match the selected backup")
    if manifest.get("size_bytes") != backup.stat().st_size:
        raise ValueError("Backup size does not match its manifest")
    expected_hash=manifest.get("sha256")
    if not isinstance(expected_hash,str) or len(expected_hash)!=64 or _sha(backup)!=expected_hash:
        raise ValueError("Backup SHA-256 does not match its manifest")
    checks=verify(backup)
    for key in ("integrity","user_version","table_count","foreign_key_errors"):
        if manifest.get(key) != checks.get(key):
            raise ValueError(f"Backup {key} does not match its manifest")
    return manifest

def restore_to_new_target(backup,target):
    backup=Path(backup).expanduser().resolve(); target=Path(target).expanduser().resolve()
    if target.exists(): raise FileExistsError(f"Refusing to overwrite existing restore target: {target}")
    if backup==target: raise ValueError("Restore target must differ from backup")
    manifest=verify_backup_manifest(backup)
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    temp=target.with_name(target.name+"."+uuid.uuid4().hex+".restore-tmp")
    src=None; out=None
    try:
        try:
            src=_ro(backup)
            out=sqlite3.connect(temp)
            src.backup(out,pages=256,sleep=0.05)
            out.commit()
        finally:
            # Close both connections even if backup(), commit(), or close()
            # fails. The outer exception handler owns temporary-file cleanup.
            try:
                if out is not None: out.close()
            finally:
                if src is not None: src.close()
        checks=verify(temp)
        if _sha(temp) != manifest["sha256"]:
            raise ValueError("Restored copy checksum differs from verified backup manifest")
        os.chmod(temp,0o600)
        # temp is created in target.parent, so this is a same-filesystem
        # atomic create-if-absent publication. Unlike os.replace(), os.link()
        # cannot overwrite a destination created after the earlier exists()
        # check. If hard links are unavailable, fail closed and preserve temp
        # cleanup rather than falling back to an overwriting operation.
        os.link(temp,target)
        temp.unlink()
        return {**checks,"restored_to":str(target),"size_bytes":target.stat().st_size,"sha256":_sha(target)}
    except Exception:
        temp.unlink(missing_ok=True)
        raise

def deployment_environment(explicit=None, render_value=None):
    """Prefer an explicit environment; treat Render runtime as production by default."""
    configured=(explicit if explicit is not None else os.getenv("JUICED_ENV","")).strip()
    if configured: return configured
    render=(render_value if render_value is not None else os.getenv("RENDER","")).strip().lower()
    return "production" if render == "true" else "development"

def validate_persistent_storage(database_path,persistent_root,environment):
    if str(environment).strip().lower() not in ("production","prod"): return
    if not persistent_root: raise RuntimeError("Production requires JUICED_PERSISTENT_ROOT for the mounted persistent volume.")
    root=Path(persistent_root).expanduser().resolve(); database=Path(database_path).expanduser().resolve()
    if not root.is_dir(): raise RuntimeError("JUICED_PERSISTENT_ROOT must be an existing mounted directory.")
    try: database.relative_to(root)
    except ValueError as exc: raise RuntimeError("Production JUICED_DB must be inside JUICED_PERSISTENT_ROOT.") from exc

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="cmd",required=True)
    b=sub.add_parser("backup"); b.add_argument("--source",default=os.getenv("JUICED_DB",str(Path(__file__).with_name("juiced.sqlite3")))); b.add_argument("--destination",default=os.getenv("JUICED_BACKUP_DIR")); b.add_argument("--retention",type=int,default=int(os.getenv("JUICED_BACKUP_RETENTION","14")))
    r=sub.add_parser("restore-check"); r.add_argument("--backup",required=True); r.add_argument("--target",required=True)
    a=p.parse_args(argv)
    try:
        if a.cmd=="backup":
            if not a.destination: p.error("Set --destination or JUICED_BACKUP_DIR")
            db,meta=create_backup(a.source,a.destination,a.retention); print(json.dumps({"status":"verified","backup":str(db),"metadata":str(meta)}))
        else: print(json.dumps({"status":"restore_validated",**restore_to_new_target(a.backup,a.target)}))
        return 0
    except Exception as exc:
        print(f"JUICED backup failed: {type(exc).__name__}: {exc}",file=sys.stderr); return 1

if __name__=="__main__": raise SystemExit(main())
