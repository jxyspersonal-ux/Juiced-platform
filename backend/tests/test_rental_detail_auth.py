"""Regression tests for admin-only rental detail reads in the legacy local API."""

import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch

import app


class RentalDetailAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "test.sqlite3")
        self.db_patch = patch.object(app, "DB_PATH", self.db_path)
        self.db_patch.start()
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
                "INSERT INTO pricing_rules(id,machine_id,duration_minutes,amount_minor) "
                "VALUES('price-1','machine-1',30,600)"
            )
            connection.execute(
                "INSERT INTO quotes(id,machine_id,pricing_rule_id,duration_minutes,"
                "amount_minor,currency,expires_at,consumed) "
                "VALUES('quote-1','machine-1','price-1',30,600,'USD',"
                "'2099-01-01T00:00:00+00:00',1)"
            )
            connection.execute(
                "INSERT INTO rentals(id,customer_ref,machine_id,quote_id,status,"
                "amount_minor,currency,duration_minutes,idempotency_key,created_at) "
                "VALUES('rental-secret','customer-1','machine-1','quote-1',"
                "'awaiting_payment',600,'USD',30,'idempotency-123','2026-01-01T00:00:00+00:00')"
            )
            connection.commit()

    def tearDown(self):
        self.db_patch.stop()
        self.tempdir.cleanup()

    def _start_server(self, host):
        server = ThreadingHTTPServer((host, 0), app.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_non_loopback_server_requires_admin_token_for_rental_details(self):
        # Binding to 0.0.0.0 means loopback-only development authorization is not valid.
        base_url = self._start_server("0.0.0.0")
        with patch.dict(os.environ, {"JUICED_ADMIN_TOKEN": ""}):
            with self.assertRaises(HTTPError) as raised:
                urlopen(f"{base_url}/api/v1/rentals/rental-secret", timeout=3)
        self.assertEqual(raised.exception.code, 401)

    def test_configured_admin_token_can_read_rental_details(self):
        base_url = self._start_server("127.0.0.1")
        with patch.dict(os.environ, {"JUICED_ADMIN_TOKEN": "test-admin-token"}):
            request = Request(
                f"{base_url}/api/v1/rentals/rental-secret",
                headers={"Authorization": "Bearer test-admin-token"},
            )
            with urlopen(request, timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b'"rental_id": "rental-secret"', response.read())


if __name__ == "__main__":
    unittest.main()
