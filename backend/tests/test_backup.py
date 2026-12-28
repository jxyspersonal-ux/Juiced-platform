import sqlite3, tempfile, unittest, sys
from pathlib import Path
BACKEND=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BACKEND))
from backup import create_backup, restore_to_new_target, validate_persistent_storage, verify, deployment_environment

class BackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.source=self.root/"live.sqlite3"
        with sqlite3.connect(self.source) as db:
            db.executescript("""
            CREATE TABLE rentals(id TEXT PRIMARY KEY,status TEXT);
            CREATE TABLE payments(id TEXT PRIMARY KEY,rental_id TEXT,provider_ref TEXT);
            CREATE TABLE inventory(serial TEXT PRIMARY KEY,state TEXT);
            CREATE TABLE audit(id TEXT PRIMARY KEY,action TEXT);
            INSERT INTO rentals VALUES('r1','paid');
            INSERT INTO payments VALUES('p1','r1','pi_test_1');
            INSERT INTO inventory VALUES('b1','available');
            INSERT INTO audit VALUES('a1','payment.reconciled');
            PRAGMA user_version=7;
            """)
    def tearDown(self): self.tmp.cleanup()
    def test_backup_restore_preserves_rental_payment_inventory_and_audit(self):
        backup,metadata=create_backup(self.source,self.root/"backups")
        self.assertEqual(verify(backup)["integrity"],"ok")
        self.assertEqual(__import__("json").loads(metadata.read_text())["user_version"],7)
        target=self.root/"restore"/"restored.sqlite3"; result=restore_to_new_target(backup,target)
        self.assertEqual(result["integrity"],"ok")
        with sqlite3.connect(target) as db:
            self.assertEqual(db.execute("SELECT status FROM rentals WHERE id='r1'").fetchone()[0],"paid")
            self.assertEqual(db.execute("SELECT provider_ref FROM payments WHERE id='p1'").fetchone()[0],"pi_test_1")
            self.assertEqual(db.execute("SELECT state FROM inventory WHERE serial='b1'").fetchone()[0],"available")
            self.assertEqual(db.execute("SELECT action FROM audit WHERE id='a1'").fetchone()[0],"payment.reconciled")
    def test_restore_never_overwrites_existing_target(self):
        backup,_=create_backup(self.source,self.root/"backups"); target=self.root/"existing.sqlite3"; target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError): restore_to_new_target(backup,target)
        self.assertEqual(target.read_bytes(),b"keep")
    def test_corrupt_backup_fails_integrity_validation(self):
        bad=self.root/"bad.sqlite3"; bad.write_bytes(b"not sqlite")
        with self.assertRaises(sqlite3.DatabaseError): verify(bad)
    def test_production_requires_explicit_persistent_mount(self):
        with self.assertRaisesRegex(RuntimeError,"JUICED_PERSISTENT_ROOT"): validate_persistent_storage(self.root/"db.sqlite3",None,"production")
        volume=self.root/"volume"; volume.mkdir()
        validate_persistent_storage(volume/"db.sqlite3",str(volume),"production")
        with self.assertRaisesRegex(RuntimeError,"inside"): validate_persistent_storage(self.root/"db.sqlite3",str(volume),"production")

    def test_restore_rejects_tampered_manifest_checksum(self):
        backup, metadata=create_backup(self.source,self.root/"backups")
        manifest=__import__("json").loads(metadata.read_text())
        manifest["sha256"]="0"*64
        metadata.write_text(__import__("json").dumps(manifest))
        with self.assertRaisesRegex(ValueError,"SHA-256"):
            restore_to_new_target(backup,self.root/"restore"/"tampered.sqlite3")

    def test_restore_rejects_modified_backup_file(self):
        backup,_=create_backup(self.source,self.root/"backups")
        with backup.open("ab") as stream: stream.write(b"tamper")
        with self.assertRaisesRegex(ValueError,"size|SHA-256"):
            restore_to_new_target(backup,self.root/"restore"/"modified.sqlite3")

    def test_restore_requires_backup_manifest(self):
        backup,_=create_backup(self.source,self.root/"backups")
        backup.with_suffix(".json").unlink()
        with self.assertRaisesRegex(FileNotFoundError,"manifest"):
            restore_to_new_target(backup,self.root/"restore"/"no-manifest.sqlite3")

    def test_render_runtime_defaults_to_production_environment(self):
        self.assertEqual(deployment_environment(None,"true"),"production")
        self.assertEqual(deployment_environment(None,"false"),"development")
        self.assertEqual(deployment_environment("staging","true"),"staging")
\n    def test_development_does_not_require_mount(self):
        validate_persistent_storage(self.source,None,"development")

if __name__=="__main__": unittest.main()
