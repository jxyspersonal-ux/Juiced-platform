"""Static regression checks for the owner dashboard's untrusted-data rendering boundary."""
from pathlib import Path
import re
import unittest


DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard.html"


class DashboardSafeRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = DASHBOARD.read_text(encoding="utf-8")

    def test_api_backed_dashboard_does_not_use_html_string_insertion_sinks(self):
        for sink in (".innerHTML", ".outerHTML", ".insertAdjacentHTML", "document.write"):
            with self.subTest(sink=sink):
                self.assertNotIn(sink, self.source)

    def test_dashboard_does_not_interpolate_api_values_into_inline_handlers(self):
        handlers = re.findall(r"\bonclick\s*=\s*(['\"])(.*?)\1", self.source, flags=re.IGNORECASE | re.DOTALL)
        self.assertTrue(handlers, "Expected only fixed, static form handlers to remain")
        for _quote, handler in handlers:
            with self.subTest(handler=handler):
                self.assertNotIn("${", handler)
                self.assertNotIn("${", handler.replace(" ", ""))

    def test_dynamic_content_helpers_use_text_and_property_apis(self):
        self.assertIn("function textCell(row,value,className)", self.source)
        self.assertIn("td.textContent=String(value??'')", self.source)
        self.assertIn("option.textContent=String(item.label??'')", self.source)
        self.assertIn("select.replaceChildren", self.source)
        self.assertNotIn("const esc=", self.source)

    def test_dynamic_actions_are_bound_by_delegation_and_data_attributes(self):
        self.assertIn("document.addEventListener('click'", self.source)
        self.assertIn("target.closest('button[data-action]')", self.source)
        self.assertIn("b.dataset.action=action", self.source)

    def test_api_record_identifiers_are_encoded_before_url_path_use(self):
        self.assertIn("encodeURIComponent(id)", self.source)
        self.assertIn("encodeURIComponent(code)", self.source)

    def test_csv_export_neutralizes_formula_like_api_venue_names(self):
        self.assertIn('untrustedText&&"=+-@".includes(raw.trimStart()[0])', self.source)
        self.assertIn("untrustedText&&/^[\\\\x00-\\\\x20]*[=+\\\\-@]/.test(raw)", self.source)
        self.assertIn("csvCell(v,i>0&&j===0)", self.source)

    def test_location_status_update_encodes_the_api_derived_identifier(self):
        self.assertIn(
            "'/api/v1/admin/locations/'+encodeURIComponent(id)+'/update'",
            self.source,
        )
        self.assertNotIn(
            "'/api/v1/admin/locations/'+id+'/update'",
            self.source,
        )


if __name__ == "__main__":
    unittest.main()
