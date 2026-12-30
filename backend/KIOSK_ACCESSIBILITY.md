# JUICED customer kiosk accessibility checks

## Changes in this implementation slice

- The viewport no longer disables zoom. Customers can pinch-zoom and use browser text scaling.
- Rental options are real buttons with explicit accessible names and an `aria-pressed` state that follows the selected price.
- The price-options container has a programmatic group name and loading state.
- Loading and quote outcomes are announced through polite, atomic status regions.
- Keyboard focus indicators apply to buttons and links.
- Video ads expose native controls; video autoplay and timed ad rotation are disabled when the operating system requests reduced motion.
- Dynamic image ads use the campaign name as alternative text. External campaign links identify their destination and new-tab behavior.

## Manual acceptance checklist

Run these checks on the actual TS58 screen and at least one desktop browser before production use:

1. **Zoom and reflow:** pinch-zoom and browser text scaling to 200%; confirm price choices, checkout summary, preview notice, and support instructions remain reachable without horizontal scrolling or clipped controls.
2. **Keyboard:** Tab through rental options and links; use Space/Enter to select a price; confirm the focus indicator remains visible and the selected button exposes pressed state.
3. **Screen reader:** verify the rental-option group label, each duration/price button name, selected state, price-loading announcement, and quote verification/error announcement.
4. **Dynamic updates:** trigger price loading, unavailable pricing, quote failure, and price mismatch; confirm announcements are useful and not repeated excessively.
5. **Ads:** verify image alternative text, the ad title, descriptive external-link name, and video controls. Confirm focus is not moved when an ad rotates.
6. **Reduced motion:** enable the operating-system reduced-motion setting; confirm video does not autoplay and ad creatives do not rotate automatically.
7. **Contrast and targets:** verify text and focus indicators against the actual display; preserve the current large price-choice hit areas and the primary action's minimum touch size.
8. **Safety messaging:** verify the preview-mode notice remains visible and checkout remains disabled; accessibility changes must not imply payment or physical release is active.

## Automation limits

The repository's legacy `backend/tests/test_flow.py` includes source-level regression checks for zoom, accessible names/pressed state, live regions, focus indicators, media controls, and reduced-motion behavior. These checks do not replace browser-based axe/WCAG scanning, keyboard testing, screen-reader testing, or physical TS58 review. No live payment or hardware release is part of this work.
