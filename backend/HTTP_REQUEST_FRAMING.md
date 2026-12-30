# HTTP request framing and body limits

The backend accepts fixed-length request bodies only. Every POST must carry exactly one unsigned decimal `Content-Length`; missing, repeated, signed, malformed, or oversized values are rejected before authorization, JSON parsing, or route-specific side effects. Any `Transfer-Encoding` header is rejected; chunked requests are not supported.

JSON request bodies are limited to 64,000 bytes. The administrator media-upload endpoint has a separate 50 MiB limit. The server reads exactly the declared number of bytes and rejects truncated bodies. Request-line/header reads use a configurable socket inactivity timeout (`JUICED_HEADER_IDLE_TIMEOUT_SECONDS`, default 10 seconds). Body reads use a separate configurable inactivity timeout (`JUICED_BODY_IDLE_TIMEOUT_SECONDS`, default 5 seconds) and an absolute body deadline (`JUICED_BODY_DEADLINE_SECONDS`, default 30 seconds). Invalid framing, truncation, and read timeouts close the connection so leftover bytes cannot be interpreted as a subsequent request.

These controls do not replace a reverse-proxy request-size limit or TLS termination policy. Configure compatible limits at the deployment edge as well.
