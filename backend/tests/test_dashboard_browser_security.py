"""Browser-level hostile-data regression tests for the owner dashboard."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit
import unittest

from playwright.sync_api import sync_playwright


BACKEND_DIR = Path(__file__).resolve().parents[1]
HOSTILE = '<img data-juiced-xss src=x onerror="window.__juicedXss=1"><svg onload="window.__juicedXss=2"></svg>'
LOCATION_ID = "venue/alpha"
MACHINE_CODE = "PCB/alpha"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


class DashboardBrowserSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            partial(QuietHandler, directory=str(BACKEND_DIR)),
        )
        cls.server_thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.server_thread.join(timeout=2)

    def setUp(self):
        self.page = self.browser.new_page()
        self.request_urls = []
        self.page.add_init_script(
            "window.__juicedXss = 0; window.setInterval = () => 0;"
        )
        self.page.route("**/api/v1/**", self._mock_api)
        self.page.goto(f"{self.base_url}/dashboard.html", wait_until="load")
        self.page.wait_for_function(
            "() => document.querySelector('#connection')?.textContent === 'Local API connected'"
        )
        self.page.wait_for_function(
            "() => document.querySelector('#supportRows')?.textContent.includes('support-category')"
        )

    def tearDown(self):
        self.page.close()

    def _mock_api(self, route):
        request = route.request
        path = urlsplit(request.url).path
        self.request_urls.append(request.url)

        if path.endswith("/machines/PCB%2Falpha/pricing") or path.endswith("/machines/PCB/alpha/pricing"):
            data = {
                "pricing": [{
                    "id": "price/alpha",
                    "duration_minutes": 30,
                    "amount_minor": 600,
                    "currency": "USD",
                    "active": True,
                }]
            }
        elif path == "/api/v1/admin/overview":
            data = {
                "machines": [{
                    "id": "machine/alpha",
                    "public_code": MACHINE_CODE,
                    "display_name": HOSTILE,
                    "status": "offline",
                    "adapter_type": "disabled",
                    "location_id": LOCATION_ID,
                    "location_name": HOSTILE,
                }],
                "paid_rentals": 0,
                "gross_minor": 0,
                "currency": "USD",
                "rental_counts": {"awaiting_payment": 0},
                "hardware_enabled": False,
            }
        elif path == "/api/v1/admin/locations":
            data = {"items": [{
                "id": LOCATION_ID,
                "name": HOSTILE,
                "timezone": HOSTILE,
                "status": "active",
                "machine_count": 1,
                "bank_count": 0,
                "rental_count": 0,
                "gross_minor": 0,
            }]}
        elif path == "/api/v1/admin/rentals":
            data = {"items": [{
                "rental_id": "rental/alpha",
                "machine_code": HOSTILE,
                "status": "pending",
                "duration_minutes": 30,
                "amount_minor": 600,
                "currency": "USD",
                "created_at": "2026-01-01T00:00:00Z",
            }]}
        elif path == "/api/v1/admin/banks":
            data = {"items": [{
                "id": "bank/alpha",
                "serial_number": HOSTILE,
                "model": HOSTILE,
                "machine_code": HOSTILE,
                "slot_number": 1,
                "status": "maintenance",
                "battery_percent": 50,
                "battery_health_percent": 90,
                "health_status": HOSTILE,
                "charging_status": HOSTILE,
                "last_seen_at": None,
            }]}
        elif path == "/api/v1/admin/machines":
            data = {"items": [{
                "id": "machine/alpha",
                "public_code": MACHINE_CODE,
                "display_name": HOSTILE,
                "status": "offline",
                "adapter_type": "disabled",
                "location_id": LOCATION_ID,
                "location_name": HOSTILE,
            }]}
        elif path == "/api/v1/admin/audit":
            data = {"items": [{
                "created_at": "2026-01-01T00:00:00Z",
                "actor_type": HOSTILE,
                "action": HOSTILE,
                "entity_type": HOSTILE,
                "entity_id": "entity/alpha",
                "metadata": {"untrusted": HOSTILE},
            }]}
        elif path == "/api/v1/admin/battery-health":
            data = {
                "low_battery": 0,
                "low_health": 0,
                "stale_telemetry": 0,
                "unknown_battery": 0,
                "total_banks": 0,
                "in_use": 0,
                "charging": 0,
            }
        elif path == "/api/v1/admin/customers":
            data = {"items": [{
                "customer_ref": "customer/alpha",
                "display_name": HOSTILE,
                "email": HOSTILE,
                "rental_count": 0,
                "spend_minor": 0,
            }]}
        elif path == "/api/v1/admin/campaigns":
            data = {"items": [{
                "id": "campaign/alpha",
                "name": HOSTILE,
                "creative_type": HOSTILE,
                "duration_seconds": 10,
                "status": "draft",
                "machine_count": 0,
                "impressions": 0,
                "clicks": 0,
            }]}
        elif path == "/api/v1/admin/reports":
            data = {
                "totals": {"rental_count": 0, "paid_rental_count": 0, "gross_minor": 0},
                "locations": [{"name": "=HYPERLINK(""https://example.invalid"")", "rental_count": 1, "gross_minor": 100}],
            }
        elif path == "/api/v1/admin/maintenance":
            data = {"items": [{
                "machine_code": HOSTILE,
                "category": HOSTILE,
                "description": HOSTILE,
                "priority": HOSTILE,
                "status": HOSTILE,
            }]}
        elif path == "/api/v1/admin/support-cases":
            data = {"items": [{
                "id": "support/alpha",
                "category": "support-category",
                "priority": HOSTILE,
                "status": HOSTILE,
            }]}
        else:
            data = {"ok": True}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(data))

    def test_api_hostile_values_are_rendered_as_text_not_executable_dom(self):
        self.assertEqual(self.page.evaluate("window.__juicedXss"), 0)
        self.assertEqual(self.page.locator("[data-juiced-xss]").count(), 0)
        self.assertEqual(self.page.locator("#locationRows").locator("img, svg, script").count(), 0)
        self.assertIn(HOSTILE, self.page.locator("#locationRows").inner_text())
        self.assertIn(HOSTILE, self.page.locator("#customerRows").inner_text())
        self.assertIn(HOSTILE, self.page.locator("#campaignRows").inner_text())
        self.assertIn(HOSTILE, self.page.locator("#auditRows").inner_text())
        self.assertIn(HOSTILE, self.page.locator("#maintenanceRows").inner_text())
        self.assertIn(HOSTILE, self.page.locator("#bankRows").inner_text())
        self.assertIn(HOSTILE, self.page.locator("#machineRows").inner_text())

    def test_api_derived_location_id_is_encoded_when_action_dispatches(self):
        self.page.locator('button[data-action="toggle-location"]').click()
        self.page.wait_for_function(
            "() => window.__juicedXss === 0"
        )
        matching = [
            url for url in self.request_urls
            if "/api/v1/admin/locations/" in url and url.endswith("/update")
        ]
        self.assertTrue(matching, "Expected the location status update request")
        self.assertTrue(
            any("/locations/venue%2Falpha/update" in url for url in matching),
            f"Location identifier was not URL-encoded: {matching}",
        )

    def test_csv_export_neutralizes_formula_like_venue_names(self):
        csv_text = self.page.evaluate(
            """async () => {
                const original = URL.createObjectURL.bind(URL);
                let captured;
                URL.createObjectURL = blob => {
                    captured = blob.text();
                    return original(blob);
                };
                latestReport = {
                    locations: [{name: '=HYPERLINK("https://example.invalid")', rental_count: 1, gross_minor: 100}]
                };
                exportReports();
                return await captured;
            }"""
        )
        self.assertIn("\"'=HYPERLINK(\"\"https://example.invalid\"\")\"", csv_text)
        self.assertIn('\"1\"', csv_text)
        self.assertIn('\"1.00\"', csv_text)


if __name__ == "__main__":
    unittest.main()
