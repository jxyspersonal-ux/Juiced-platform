import os, sqlite3, tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
BACKEND=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BACKEND))
import backup as backup_module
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

    def test_restore_does_not_overwrite_target_created_during_publication(self):
        backup,_=create_backup(self.source,self.root/"backups")
        target=self.root/"raced.sqlite3"
        real_link=os.link

        def create_target_before_atomic_link(source,temp_target):
            target.write_bytes(b"created by concurrent process")
            return real_link(source,temp_target)

        with patch("backup.os.link", side_effect=create_target_before_atomic_link):
            with self.assertRaises(FileExistsError):
                restore_to_new_target(backup,target)

        self.assertEqual(target.read_bytes(),b"created by concurrent process")
        self.assertEqual(list(self.root.glob("*.restore-tmp")),[])
    def test_corrupt_backup_fails_integrity_validation(self):
        bad=self.root/"bad.sqlite3"; bad.write_bytes(b"not sqlite")
        with self.assertRaises(sqlite3.DatabaseError): verify(bad)
    def test_production_requires_explicit_persistent_mount(self):
        with self.assertRaisesRegex(RuntimeError,"JUICED_PERSISTENT_ROOT"): validate_persistent_storage(self.root/"db.sqlite3",None,"production")
        volume=self.root/"volume"; volume.mkdir()
        validate_persistent_storage(volume/"db.sqlite3",str(volume),"production")
        with self.assertRaisesRegex(RuntimeError,"inside"): validate_persistent_storage(self.root/"db.sqlite3",str(volume),"production")

    def test_failed_restore_copy_removes_partial_temporary_file(self):
        backup,_=create_backup(self.source,self.root/"backups")
        target=self.root/"restore"/"failed.sqlite3"
        real_ro=backup_module._ro

        class FailingRestoreSource:
            def backup(self,*_args,**_kwargs):
                raise RuntimeError("injected restore copy failure")
            def close(self):
                pass

        with patch("backup._ro",side_effect=[real_ro(backup),FailingRestoreSource()]):
            with self.assertRaisesRegex(RuntimeError,"injected restore copy failure"):
                restore_to_new_target(backup,target)

        self.assertFalse(target.exists())
        self.assertEqual(list(target.parent.glob("*.restore-tmp")),[])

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

    def test_development_does_not_require_mount(self):
        validate_persistent_storage(self.source,None,"development")

    def test_retention_preserves_unrelated_prefix_matching_files(self):
        backup_dir = self.root / "backups"
        first_backup, first_manifest = create_backup(self.source, backup_dir, retention=14)
        os.utime(first_backup, (1, 1))
        unrelated = backup_dir / "juiced-important.sqlite3"
        unrelated.write_bytes(b"operator-managed file")
        os.utime(unrelated, (1, 1))

        second_backup, second_manifest = create_backup(self.source, backup_dir, retention=1)

        self.assertTrue(second_backup.is_file())
        self.assertTrue(second_manifest.is_file())
        self.assertFalse(first_backup.exists())
        self.assertFalse(first_manifest.exists())
        self.assertEqual(unrelated.read_bytes(), b"operator-managed file")

    def test_failed_online_backup_removes_partial_temporary_file(self):
        backup_dir = self.root / "backups"
        real_connect = sqlite3.connect
        calls = 0

        class FailingSourceConnection(sqlite3.Connection):
            def backup(self, *_args, **_kwargs):
                raise RuntimeError("injected online backup failure")

        def connect_with_injected_failure(database, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return real_connect(
                    database, *args, factory=FailingSourceConnection, **kwargs
                )
            Path(database).write_bytes(b"partial backup")
            return real_connect(database, *args, **kwargs)

        with patch("backup.sqlite3.connect", side_effect=connect_with_injected_failure):
            with self.assertRaisesRegex(RuntimeError, "injected online backup failure"):
                create_backup(self.source, backup_dir)

        self.assertEqual(list(backup_dir.glob("*.tmp")), [])
        self.assertEqual(list(backup_dir.glob("*.sqlite3")), [])


    def test_backup_rejects_missing_source_database_without_creating_artifacts(self):
        missing = self.root / "missing.sqlite3"
        backup_dir = self.root / "backups"
        with self.assertRaises(FileNotFoundError):
            create_backup(missing, backup_dir)
        self.assertFalse(backup_dir.exists())

    def test_restore_rejects_missing_backup_file_without_publishing_target(self):
        backup, _ = create_backup(self.source, self.root / "backups")
        backup.unlink()
        target = self.root / "restore" / "missing-backup.sqlite3"
        with self.assertRaises(FileNotFoundError):
            restore_to_new_target(backup, target)
        self.assertFalse(target.exists())
        self.assertEqual(list(target.parent.glob("*.restore-tmp")), [])


if __name__=="__main__": unittest.main()
