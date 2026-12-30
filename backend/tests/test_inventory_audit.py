"""Regression tests for reasoned, attributable manual power-bank inventory changes."""

import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

import app


class InventoryAuditTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "inventory.sqlite3")
        self.db_patch = patch.object(app, "DB_PATH", self.db_path)
        self.db_patch.start()
        self.token_patch = patch.dict(os.environ, {"JUICED_ADMIN_TOKEN": "inventory-test-token"})
        self.token_patch.start()
        app.init_db()
        with app.db() as connection:
            connection.execute(
                "INSERT INTO locations(id,name) VALUES('loc-1','Test location')"
            )
            connection.execute(
                "INSERT INTO machines(id,public_code,display_name,location_id) "
                "VALUES('machine-1','TEST001','Test kiosk','loc-1')"
            )
            connection.execute(
                "INSERT INTO power_banks(id,serial_number,model,machine_id,slot_number,status,created_at) "
                "VALUES('bank-1','BANK-001','TS58-bank','machine-1',1,'available','2026-01-01T00:00:00+00:00')"
            )
            connection.commit()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.token_patch.stop()
        self.db_patch.stop()
        self.tempdir.cleanup()

    def post(self, path, payload):
        request = Request(
            self.base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": "Bearer inventory-test-token",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        return urlopen(request, timeout=3)

    def test_status_change_requires_reason_and_operator(self):
        with self.assertRaises(HTTPError) as raised:
            self.post(
                "/api/v1/admin/inventory/status",
                {"serial_number": "BANK-001", "status": "missing"},
            )
        self.assertEqual(raised.exception.code, 400)
        with app.db() as connection:
            bank = connection.execute(
                "SELECT status FROM power_banks WHERE serial_number='BANK-001'"
            ).fetchone()
            self.assertEqual(bank["status"], "available")

    def test_status_change_records_actor_reason_and_previous_state(self):
        with self.post(
            "/api/v1/admin/inventory/status",
            {
                "serial_number": "BANK-001",
                "status": "missing",
                "actor_label": "Operator A",
                "reason": "Physical count confirmed bank absent",
            },
        ) as response:
            self.assertEqual(response.status, 200)
        with app.db() as connection:
            event = connection.execute(
                "SELECT actor_ref,metadata FROM audit_logs "
                "WHERE action='bank.status_changed' ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            metadata = json.loads(event["metadata"])
            self.assertIn("Operator A", event["actor_ref"])
            self.assertEqual(metadata["previous_status"], "available")
            self.assertEqual(metadata["status"], "missing")
            self.assertEqual(metadata["reason"], "Physical count confirmed bank absent")

    def test_assignment_records_reason_and_previous_slot(self):
        with self.post(
            "/api/v1/admin/banks/assign",
            {
                "serial_number": "BANK-001",
                "machine_code": "TEST001",
                "slot_number": 2,
                "actor_label": "Operator B",
                "reason": "Verified physical slot during manual count",
            },
        ) as response:
            self.assertEqual(response.status, 200)
        with app.db() as connection:
            event = connection.execute(
                "SELECT actor_ref,metadata FROM audit_logs "
                "WHERE action='bank.slot_assigned' ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
            metadata = json.loads(event["metadata"])
            self.assertIn("Operator B", event["actor_ref"])
            self.assertEqual(metadata["previous_slot_number"], 1)
            self.assertEqual(metadata["slot_number"], 2)
            self.assertEqual(metadata["reason"], "Verified physical slot during manual count")


if __name__ == "__main__":
    unittest.main()
