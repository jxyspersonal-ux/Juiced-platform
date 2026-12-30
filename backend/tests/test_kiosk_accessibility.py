import re
import unittest
from pathlib import Path

KIOSK = Path(__file__).resolve().parents[1] / "kiosk.html"

class KioskAccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = KIOSK.read_text(encoding="utf-8")

    def test_viewport_allows_zoom(self):
        match = re.search(r'<meta name="viewport" content="([^"]+)"', self.html)
        self.assertIsNotNone(match)
        self.assertNotIn("user-scalable=no", match.group(1))
        self.assertNotIn("maximum-scale=1", match.group(1))

    def test_price_choices_have_group_and_selection_semantics(self):
        self.assertIn('id="prices" role="group" aria-label="Rental duration and price options"', self.html)
        self.assertIn("setAttribute('aria-pressed','false')", self.html)
        self.assertIn("el.setAttribute('aria-pressed','true')", self.html)

    def test_status_regions_are_announced_atomically(self):
        self.assertIn('role="status" aria-live="polite" aria-atomic="true"', self.html)

    def test_narrow_layout_stacks_steps_and_prices(self):
        self.assertIn("@media(max-width:520px)", self.html)
        self.assertIn(".steps{grid-template-columns:1fr}", self.html)
        self.assertIn(".prices{grid-template-columns:1fr}", self.html)

    def test_keyboard_focus_and_motion_preferences_are_supported(self):
        self.assertIn("button:focus-visible,a:focus-visible", self.html)
        self.assertIn(".price:focus-visible,.btn:focus-visible", self.html)
        self.assertIn("prefers-reduced-motion: reduce", self.html)

    def test_video_ads_have_controls_and_descriptive_accessible_text(self):
        self.assertIn("media.controls=true", self.html)
        self.assertIn("media.alt=ad.name", self.html)
        self.assertIn("opens in a new tab", self.html)

    def test_ad_rotation_never_removes_focused_media_or_link(self):
        self.assertIn("panel.addEventListener('focusin'", self.html)
        self.assertIn("panel.addEventListener('focusout'", self.html)
        self.assertIn("panel.matches(':focus-within')", self.html)
        self.assertIn("if(!panel.matches(':focus-within'))showNext()", self.html)
        self.assertIn("rotationDelay*1000", self.html)

if __name__ == "__main__":
    unittest.main()
