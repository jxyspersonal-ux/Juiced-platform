# Owner dashboard safe-rendering rules

The owner dashboard consumes API/database-controlled values, including location names, customer names and references, campaign names, support descriptions, audit metadata, machine identifiers, and bank serial numbers. Treat all such values as untrusted.

## Required rendering pattern

- Create elements with `document.createElement`.
- Put all untrusted display values in `textContent`.
- Set input values and option values through DOM properties.
- Add controls with `addEventListener` or the dashboard's delegated `data-action` dispatcher.
- Keep identifiers in `dataset` properties, then validate or URL-encode them before using them in request paths.
- Allowlist URL schemes and origins before assigning any API-controlled URL to `href` or `src`.
- Use fixed, developer-authored markup only. Never interpolate API values into HTML strings or inline JavaScript.

## Prohibited patterns

Do not use `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, or `new Function` to render API data. HTML escaping is not a JavaScript-string encoder and is not a substitute for context-safe DOM APIs.

## Review checklist

1. Search the full dashboard and any embedded owner-facing scripts for HTML-string insertion sinks.
2. Trace every dynamic value from its API response to the final DOM sink.
3. Confirm text uses `textContent`, form controls use property assignments, and identifiers are not concatenated into executable handlers.
4. Check every dynamic URL against an explicit protocol/origin allowlist before assigning it.
5. Add a regression test with hostile strings containing quotes, angle brackets, event-handler text, and script-like payloads.
6. Keep administrative authorization unchanged; DOM safety does not replace server-side access control.

## Browser regression coverage

`backend/tests/test_dashboard_browser_security.py` launches Chromium through Playwright, serves the dashboard locally, and intercepts API responses with hostile HTML/SVG payloads. It verifies that those values remain text, no injected image/SVG/script nodes appear, the test execution sentinel is not triggered, API-derived location IDs are URL-encoded when an action dispatches, and CSV venue names are neutralized before spreadsheet export. The focused GitHub Actions workflow installs Chromium and runs both the static and browser-level suites.

## Content Security Policy status

The browser regression suite verifies DOM-safe rendering and selected browser behaviors; it does not prove that a Content Security Policy is present or effective. The current dashboard-serving route was observed to set content type, content length, and no-store cache headers, but no CSP header was present in that route. CSP design and validation remain a separate security task. Because the dashboard still contains developer-authored inline scripts and static event handlers, do not claim that a strict enforced CSP is ready without a nonce/hash strategy or removal of those inline constructs.


