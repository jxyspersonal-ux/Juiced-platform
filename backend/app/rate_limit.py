"""Persistent, concurrency-safe throttling for public customer rental endpoints."""
import hashlib
import hmac
import ipaddress
import os
import time

from fastapi import HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from .models import RateLimitBucket, utcnow


def _positive_env(name: str, default: int, maximum: int = 10000) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if 1 <= value <= maximum else default


def _trusted_proxy_networks():
    raw = os.getenv("JUICED_TRUSTED_PROXY_CIDRS", "").strip()
    networks = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            raise HTTPException(503, detail={"error": "rate_limit_configuration_invalid"})
    return networks


def client_ip(request: Request) -> str:
    """Use forwarding metadata only when the direct peer is explicitly trusted."""
    peer = request.client.host if request.client else None
    if not peer:
        raise HTTPException(503, detail={"error": "client_identity_unavailable"})
    try:
        peer_ip = ipaddress.ip_address(peer)
    except ValueError:
        raise HTTPException(503, detail={"error": "client_identity_unavailable"})
    networks = _trusted_proxy_networks()
    if not any(peer_ip in network for network in networks):
        return peer_ip.compressed
    forwarded = request.headers.get("x-forwarded-for", "")
    chain = []
    for item in forwarded.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            chain.append(ipaddress.ip_address(item))
        except ValueError:
            raise HTTPException(400, detail={"error": "invalid_forwarded_client_chain"})
    if not chain:
        return peer_ip.compressed
    # Walk from the proxy-facing end. Skip only explicitly trusted hops.
    candidate = peer_ip
    for hop in reversed(chain):
        if not any(candidate in network for network in networks):
            break
        candidate = hop
    return candidate.compressed


def _bucket_key(scope: str, identity: str) -> str:
    secret = os.getenv("JUICED_RATE_LIMIT_HMAC_SECRET", "")
    if len(secret) < 32:
        raise HTTPException(503, detail={"error": "rate_limit_not_configured"})
    material = (scope + ":" + identity).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), material, hashlib.sha256).hexdigest()


def _increment(db: Session, key: str, window_start: int, now_epoch: int) -> int:
    values = {"bucket_key": key, "window_start_epoch": window_start, "hits": 1, "updated_at": utcnow()}
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        statement = pg_insert(RateLimitBucket).values(**values)
    elif dialect == "sqlite":
        statement = sqlite_insert(RateLimitBucket).values(**values)
    else:
        raise HTTPException(503, detail={"error": "rate_limit_storage_unsupported"})
    statement = statement.on_conflict_do_update(
        index_elements=["bucket_key", "window_start_epoch"],
        set_={"hits": RateLimitBucket.hits + 1, "updated_at": utcnow()},
    ).returning(RateLimitBucket.hits)
    return int(db.scalar(statement))


def enforce_public_rental_limit(
    request: Request,
    db: Session,
    *,
    endpoint: str,
    machine_id: str,
) -> None:
    """Enforce independent client and machine buckets using atomic DB upserts."""
    now = int(time.time())
    window_seconds = _positive_env("JUICED_RATE_LIMIT_WINDOW_SECONDS", 60, 3600)
    window_start = now - (now % window_seconds)
    if endpoint == "quote":
        client_limit = _positive_env("JUICED_QUOTE_CLIENT_LIMIT", 30)
        machine_limit = _positive_env("JUICED_QUOTE_MACHINE_LIMIT", 120)
    elif endpoint == "rental":
        client_limit = _positive_env("JUICED_RENTAL_CLIENT_LIMIT", 5)
        machine_limit = _positive_env("JUICED_RENTAL_MACHINE_LIMIT", 20)
    else:
        raise HTTPException(500, detail={"error": "rate_limit_scope_invalid"})

    ip = client_ip(request)
    client_key = _bucket_key(endpoint + ":client", ip)
    machine_key = _bucket_key(endpoint + ":machine", machine_id)
    try:
        client_hits = _increment(db, client_key, window_start, now)
        machine_hits = _increment(db, machine_key, window_start, now)
        # Bound retention to the active window plus one preceding window.
        db.execute(delete(RateLimitBucket).where(
            RateLimitBucket.window_start_epoch < window_start - window_seconds
        ))
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        raise HTTPException(503, detail={"error": "rate_limit_storage_unavailable"}) from exc

    if client_hits > client_limit or machine_hits > machine_limit:
        retry_after = max(1, window_start + window_seconds - now)
        raise HTTPException(
            status_code=429,
            detail={"error": "rate_limit_exceeded", "scope": endpoint, "retry_after_seconds": retry_after},
            headers={"Retry-After": str(retry_after)},
        )
