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

The static regression suite currently verifies that the dashboard contains no HTML-string insertion sinks, no interpolated inline handlers, and uses DOM text/property APIs. Browser-level hostile-payload testing should be added when a browser test harness is available.
