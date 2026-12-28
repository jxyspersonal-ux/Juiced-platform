import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app


class ShortTimeoutHandler(app.Handler):
    request_timeout_seconds = 0.25


class RequestFramingTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(app, "DB_PATH", Path(self.tempdir.name) / "framing.sqlite3")
        self.db_patch.start()
        self.token_patch = patch.dict(os.environ, {"JUICED_ADMIN_TOKEN": ""})
        self.token_patch.start()
        app.init_db()
        self.server = app.ThreadingHTTPServer(("127.0.0.1", 0), ShortTimeoutHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.address = ("127.0.0.1", self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.token_patch.stop()
        self.db_patch.stop()
        self.tempdir.cleanup()

    def exchange(self, headers, body=b"", pause=0):
        request = b"POST /api/v1/admin/locations HTTP/1.1\r\nHost: localhost\r\n"
        request += headers + b"Connection: close\r\n\r\n" + body
        with socket.create_connection(self.address, timeout=2) as client:
            client.settimeout(2)
            client.sendall(request)
            if pause:
                time.sleep(pause)
            chunks = []
            while True:
                try:
                    chunk = client.recv(4096)
                except socket.timeout:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
        response = b"".join(chunks)
        status = int(response.split(b" ", 2)[1])
        payload = response.split(b"\r\n\r\n", 1)[1]
        return status, json.loads(payload)

    def location_count(self):
        with app.db() as connection:
            return connection.execute("SELECT COUNT(*) FROM locations").fetchone()[0]

    def test_rejects_malformed_content_length(self):
        status, body = self.exchange(b"Content-Length: 2x\r\n", b"{}")
        self.assertEqual(status, 400)
        self.assertIn("Content-Length", body["error"])
        self.assertEqual(self.location_count(), 0)

    def test_rejects_negative_content_length(self):
        status, _ = self.exchange(b"Content-Length: -1\r\n")
        self.assertEqual(status, 400)
        self.assertEqual(self.location_count(), 0)

    def test_rejects_duplicate_content_length(self):
        status, _ = self.exchange(b"Content-Length: 2\r\nContent-Length: 2\r\n", b"{}")
        self.assertEqual(status, 400)
        self.assertEqual(self.location_count(), 0)

    def test_rejects_transfer_encoding(self):
        status, _ = self.exchange(b"Transfer-Encoding: chunked\r\n")
        self.assertEqual(status, 400)
        self.assertEqual(self.location_count(), 0)

    def test_rejects_transfer_encoding_and_content_length(self):
        status, _ = self.exchange(
            b"Transfer-Encoding: chunked\r\nContent-Length: 2\r\n", b"{}"
        )
        self.assertEqual(status, 400)
        self.assertEqual(self.location_count(), 0)

    def test_rejects_oversized_json_before_reading_body(self):
        status, _ = self.exchange(b"Content-Length: 64001\r\n")
        self.assertEqual(status, 413)
        self.assertEqual(self.location_count(), 0)

    def test_rejects_truncated_body_and_closes_connection(self):
        status, _ = self.exchange(b"Content-Length: 20\r\n", b"{}", pause=0.4)
        self.assertEqual(status, 408)
        self.assertEqual(self.location_count(), 0)

    def test_slow_drip_body_exceeds_total_deadline(self):
        request = (
            b"POST /api/v1/admin/locations HTTP/1.1\\r\\n"
            b"Host: localhost\\r\\nContent-Length: 20\\r\\n"
            b"Content-Type: application/json\\r\\nConnection: close\\r\\n\\r\\n"
        )
        with socket.create_connection(self.address, timeout=2) as client:
            client.settimeout(2)
            client.sendall(request + b"{")
            time.sleep(0.15)
            client.sendall(b'"')
            time.sleep(0.15)
            client.sendall(b"x")
            response = bytearray()
            while True:
                try:
                    chunk = client.recv(4096)
                except socket.timeout:
                    break
                if not chunk:
                    break
                response.extend(chunk)
        status = int(bytes(response).split(b" ", 2)[1])
        self.assertEqual(status, 408)
        self.assertEqual(self.location_count(), 0)

    def test_valid_json_request_still_succeeds(self):
        payload = b'{"name":"Framing Test Location"}'
        status, body = self.exchange(
            f"Content-Length: {len(payload)}\r\nContent-Type: application/json\r\n".encode(),
            payload,
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["name"], "Framing Test Location")
        self.assertEqual(self.location_count(), 1)


if __name__ == "__main__":
    unittest.main()
