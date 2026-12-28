import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backup_restore import BackupError, backup_database, restore_to_new_path, validate_database_storage, verify_backup

class BackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source.sqlite3"
        self.backups = self.root / "backups"
        with sqlite3.connect(self.source) as db:
            db.executescript("""
                PRAGMA user_version=7;
                CREATE TABLE rentals(id TEXT PRIMARY KEY, status TEXT NOT NULL, amount_minor INTEGER NOT NULL);
                CREATE TABLE payments(id TEXT PRIMARY KEY, rental_id TEXT NOT NULL, provider_ref TEXT NOT NULL);
                CREATE TABLE power_banks(id TEXT PRIMARY KEY, serial_number TEXT NOT NULL);
                CREATE TABLE audit_logs(id TEXT PRIMARY KEY, action TEXT NOT NULL);
                INSERT INTO rentals VALUES ('rental-fixture', 'paid', 600);
                INSERT INTO payments VALUES ('payment-fixture', 'rental-fixture', 'test-provider-ref');
                INSERT INTO power_banks VALUES ('bank-fixture', 'TEST-BANK-001');
                INSERT INTO audit_logs VALUES ('audit-fixture', 'fixture.created');
            """)

    def tearDown(self):
        self.temp.cleanup()

    def test_online_backup_restore_preserves_operational_records(self):
        result = backup_database(self.source, self.backups)
        backup = Path(result["path"])
        manifest = verify_backup(backup)
        self.assertEqual(manifest["integrity_check"], "ok")
        self.assertEqual(manifest["sqlite_user_version"], 7)
        restored = self.root / "restore" / "rehearsal.sqlite3"
        restore_to_new_path(backup, restored)
        with sqlite3.connect(restored) as db:
            self.assertEqual(db.execute("SELECT status,amount_minor FROM rentals WHERE id='rental-fixture'").fetchone(), ("paid", 600))
            self.assertEqual(db.execute("SELECT provider_ref FROM payments WHERE id='payment-fixture'").fetchone()[0], "test-provider-ref")
            self.assertEqual(db.execute("SELECT serial_number FROM power_banks WHERE id='bank-fixture'").fetchone()[0], "TEST-BANK-001")
            self.assertEqual(db.execute("SELECT action FROM audit_logs WHERE id='audit-fixture'").fetchone()[0], "fixture.created")

    def test_corrupt_backup_is_rejected(self):
        backup = Path(backup_database(self.source, self.backups)["path"])
        with backup.open("ab") as stream:
            stream.write(b"corrupt")
        with self.assertRaises(BackupError):
            verify_backup(backup)

    def test_restore_refuses_to_overwrite_existing_target(self):
        backup = Path(backup_database(self.source, self.backups)["path"])
        target = self.root / "existing.sqlite3"
        target.write_bytes(b"do-not-overwrite")
        with self.assertRaises(BackupError):
            restore_to_new_path(backup, target)
        self.assertEqual(target.read_bytes(), b"do-not-overwrite")

    def test_missing_manifest_is_rejected(self):
        backup = Path(backup_database(self.source, self.backups)["path"])
        backup.with_suffix(backup.suffix + ".json").unlink()
        with self.assertRaises(BackupError):
            verify_backup(backup)

    def test_production_requires_explicit_persistent_mount(self):
        with self.assertRaises(BackupError):
            validate_database_storage(self.root / "app.sqlite3", None, "production")
        with self.assertRaises(BackupError):
            validate_database_storage(self.root / "app.sqlite3", str(self.root), "production")
        self.assertTrue(validate_database_storage(self.root / "data" / "app.sqlite3", str(self.root), "production"))
        self.assertTrue(validate_database_storage(self.root / "app.sqlite3", None, "development"))

if __name__ == "__main__":
    unittest.main()
