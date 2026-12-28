from pathlib import Path
import re


KIOSK = Path(__file__).resolve().parents[1] / "kiosk.html"


def test_kiosk_viewport_allows_user_zoom():
    html = KIOSK.read_text(encoding="utf-8")
    viewport = re.search(r'<meta name="viewport" content="([^"]+)"', html)
    assert viewport
    assert "user-scalable=no" not in viewport.group(1)
    assert "maximum-scale=1" not in viewport.group(1)


def test_price_choices_expose_programmatic_selection_state():
    html = KIOSK.read_text(encoding="utf-8")
    assert "setAttribute('aria-pressed','false')" in html
    assert "el.setAttribute('aria-pressed','true')" in html
    assert "Available rental durations" in html


def test_dynamic_checkout_status_is_announced_atomically():
    html = KIOSK.read_text(encoding="utf-8")
    assert 'role="status" aria-live="polite" aria-atomic="true"' in html


def test_narrow_layout_stacks_steps_and_price_choices():
    html = KIOSK.read_text(encoding="utf-8")
    assert "@media(max-width:520px)" in html
    assert ".steps{grid-template-columns:1fr}" in html
    assert ".prices{grid-template-columns:1fr}" in html


def test_keyboard_focus_indicator_covers_links_buttons_and_prices():
    html = KIOSK.read_text(encoding="utf-8")
    assert ".price:focus-visible,.btn:focus-visible,a:focus-visible" in html
