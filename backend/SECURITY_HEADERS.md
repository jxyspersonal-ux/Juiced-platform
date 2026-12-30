# JUICED HTTP security headers and CSP rollout

## Current application policy

The legacy HTTP handler applies the following headers centrally from `Handler.end_headers()`, so JSON, dashboard HTML, kiosk HTML, uploaded creative assets, and generated HTTP error responses receive the same baseline:

- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `X-Frame-Options: DENY`
- `Permissions-Policy: camera=(), microphone=(), geolocation=(), usb=()`
- `Content-Security-Policy-Report-Only` (transitional; not enforcement)

HSTS is intentionally not emitted by the application. Configure it only at the HTTPS-terminating edge after confirming all intended hosts are HTTPS-only. Local HTTP development must not receive HSTS.

## Report-only CSP inventory

The current dashboard and kiosk HTML contain inline JavaScript and CSS and do not declare external script/style/font dependencies in their static markup. Kiosk campaign creatives may be served from same-origin uploaded assets or HTTPS creative URLs. The initial report-only policy therefore:

- defaults resources to same origin;
- reports existing inline script/style blocks as violations; because the header is report-only, those blocks continue to execute during inventory;
- permits HTTPS images and media for remote campaign creatives, plus local/data/blob media sources;
- limits API connections, fonts, and forms to same origin (with data fonts allowed);
- denies object/embed, nested frames, and framing by every origin;
- does not allow remote script or stylesheet origins.

The inline script/style violations are expected during this report-only phase. Replace inline scripts/styles with nonces or stable hashes, or move them to same-origin assets, before enforcing a restrictive policy. Do not add broad remote script origins to make violations disappear.

## Rollout gates

1. Deploy report-only headers to a staging host and exercise the owner dashboard, kiosk plan display, customer preview, payment-state UI, uploaded and remote HTTPS ad creatives, and ad click-through.
2. Record CSP violations from browser developer tools and identify the exact page/resource/directive. Do not copy customer data, authorization values, or payment payloads into issue reports.
3. For every violation, either remove the dependency, self-host it, or document a narrow source exception with a reason and owner. Do not permit remote scripts without a separate security review.
4. Convert inline script/style blocks to nonce/hash or same-origin files. Add browser smoke tests that fail on CSP violations for the supported flows.
5. Tighten image/media origins to the actual approved creative hosts, and tighten other directives to observed requirements.
6. Only then move from report-only to enforced `Content-Security-Policy`. Keep `frame-ancestors 'none'` and the matching `X-Frame-Options: DENY` unless a documented product requirement changes.
7. Configure HSTS at the verified TLS edge, not in this HTTP handler.

## Known limitations

- Report-only mode observes but does not block violations. This PR does not claim that CSP currently prevents XSS.
- This initial policy does not configure a Reporting API endpoint; browser developer tools are the current observation mechanism.
- No CSP enforcement or third-party script dependency is introduced.
- Browser-level acceptance is still required against the deployed staging origin. Unit tests prove header presence and error-path coverage, not end-to-end browser compatibility.
- Issues #40 and #42 address unsafe dashboard DOM/inline-handler rendering. Security headers are defense in depth and do not replace those fixes.

## Test coverage

The backend integration tests assert the baseline headers on JSON, dashboard HTML, kiosk HTML, a 404 response, and uploaded media. They also assert report-only mode and verify HSTS is absent on the local HTTP test server.
