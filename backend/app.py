#!/usr/bin/env python3
"""JUICED local backend MVP. Hardware fulfillment is deliberately disabled."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import sqlite3, json, os, uuid, hmac, hashlib, ipaddress, mimetypes
from datetime import datetime, timezone, timedelta
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("JUICED_DB", ROOT / "juiced.sqlite3"))
WEBHOOK_SECRET = os.getenv("JUICED_DEV_WEBHOOK_SECRET", "local-dev-only-change-me")
HARDWARE_ENABLED = False

def now():
    return datetime.now(timezone.utc).isoformat()

@contextmanager
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        yield con
    finally:
        con.close()

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS locations(id TEXT PRIMARY KEY, name TEXT NOT NULL, timezone TEXT NOT NULL DEFAULT 'America/Chicago', status TEXT NOT NULL DEFAULT 'active');
        CREATE TABLE IF NOT EXISTS machines(id TEXT PRIMARY KEY, public_code TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL, location_id TEXT REFERENCES locations(id), status TEXT NOT NULL DEFAULT 'offline', adapter_type TEXT NOT NULL DEFAULT 'disabled', last_seen_at TEXT);
        CREATE TABLE IF NOT EXISTS pricing_rules(id TEXT PRIMARY KEY, machine_id TEXT REFERENCES machines(id), duration_minutes INTEGER NOT NULL CHECK(duration_minutes>0), amount_minor INTEGER NOT NULL CHECK(amount_minor>=0), currency TEXT NOT NULL DEFAULT 'USD', active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS quotes(id TEXT PRIMARY KEY, machine_id TEXT NOT NULL REFERENCES machines(id), pricing_rule_id TEXT NOT NULL REFERENCES pricing_rules(id), duration_minutes INTEGER NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, expires_at TEXT NOT NULL, consumed INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS rentals(id TEXT PRIMARY KEY, customer_ref TEXT NOT NULL, machine_id TEXT NOT NULL REFERENCES machines(id), quote_id TEXT NOT NULL UNIQUE REFERENCES quotes(id), status TEXT NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, duration_minutes INTEGER NOT NULL, idempotency_key TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL, paid_at TEXT, returned_at TEXT);
        CREATE TABLE IF NOT EXISTS payments(id TEXT PRIMARY KEY, rental_id TEXT NOT NULL REFERENCES rentals(id), provider TEXT NOT NULL, provider_ref TEXT UNIQUE, event_ref TEXT UNIQUE, status TEXT NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, verified_at TEXT);
        CREATE TABLE IF NOT EXISTS stripe_payment_intents(id TEXT PRIMARY KEY, rental_id TEXT NOT NULL UNIQUE REFERENCES rentals(id), provider_ref TEXT NOT NULL UNIQUE, status TEXT NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit_logs(id TEXT PRIMARY KEY, actor_type TEXT NOT NULL, actor_ref TEXT, action TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, metadata TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS power_banks(
            id TEXT PRIMARY KEY, serial_number TEXT UNIQUE NOT NULL, model TEXT NOT NULL,
            machine_id TEXT REFERENCES machines(id), slot_number INTEGER,
            status TEXT NOT NULL DEFAULT 'available',
            battery_percent INTEGER CHECK(battery_percent BETWEEN 0 AND 100),
            battery_health_percent INTEGER CHECK(battery_health_percent BETWEEN 0 AND 100),
            health_status TEXT NOT NULL DEFAULT 'unknown', charging_status TEXT NOT NULL DEFAULT 'unknown',
            firmware_version TEXT, last_seen_at TEXT, created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS power_banks_machine_status_idx ON power_banks(machine_id,status);
        CREATE INDEX IF NOT EXISTS rentals_status_created_idx ON rentals(status, created_at DESC);
        CREATE TABLE IF NOT EXISTS maintenance_records(
            id TEXT PRIMARY KEY, machine_id TEXT NOT NULL REFERENCES machines(id),
            category TEXT NOT NULL, description TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
            priority TEXT NOT NULL DEFAULT 'normal', created_at TEXT NOT NULL, resolved_at TEXT
        );
        CREATE INDEX IF NOT EXISTS maintenance_machine_status_idx ON maintenance_records(machine_id,status);
        CREATE TABLE IF NOT EXISTS support_cases(
            id TEXT PRIMARY KEY, rental_id TEXT REFERENCES rentals(id), machine_id TEXT REFERENCES machines(id),
            contact_ref TEXT, category TEXT NOT NULL, description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open', priority TEXT NOT NULL DEFAULT 'normal',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS support_status_created_idx ON support_cases(status,created_at DESC);
        CREATE TABLE IF NOT EXISTS customers(
            id TEXT PRIMARY KEY, customer_ref TEXT UNIQUE NOT NULL, display_name TEXT, email TEXT,
            phone TEXT, created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active'
        );
        CREATE TABLE IF NOT EXISTS campaigns(
            id TEXT PRIMARY KEY, name TEXT NOT NULL, creative_url TEXT, creative_type TEXT NOT NULL DEFAULT 'image',
            target_url TEXT, starts_at TEXT, ends_at TEXT, duration_seconds INTEGER NOT NULL DEFAULT 10 CHECK(duration_seconds BETWEEN 1 AND 3600), status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS campaign_targets(
            campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
            machine_id TEXT NOT NULL REFERENCES machines(id) ON DELETE CASCADE,
            PRIMARY KEY(campaign_id,machine_id)
        );
        CREATE TABLE IF NOT EXISTS ad_events(
            id TEXT PRIMARY KEY, campaign_id TEXT NOT NULL REFERENCES campaigns(id),
            machine_id TEXT NOT NULL REFERENCES machines(id), event_type TEXT NOT NULL,
            occurred_at TEXT NOT NULL, session_ref TEXT
        );
        CREATE TABLE IF NOT EXISTS rental_extensions(
            id TEXT PRIMARY KEY, rental_id TEXT NOT NULL REFERENCES rentals(id),
            added_minutes INTEGER NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'quoted', created_at TEXT NOT NULL, paid_at TEXT
        );
        CREATE TABLE IF NOT EXISTS rental_adjustments(
            id TEXT PRIMARY KEY, rental_id TEXT NOT NULL REFERENCES rentals(id),
            adjustment_type TEXT NOT NULL, amount_minor INTEGER NOT NULL, currency TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'estimated', created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS campaigns_status_idx ON campaigns(status,starts_at,ends_at);
        CREATE INDEX IF NOT EXISTS ad_events_campaign_idx ON ad_events(campaign_id,event_type,occurred_at);
        """)
        # Backward-compatible migration for databases created before per-ad display duration.
        campaign_columns = {row[1] for row in c.execute("PRAGMA table_info(campaigns)")}
        if "duration_seconds" not in campaign_columns:
            c.execute("ALTER TABLE campaigns ADD COLUMN duration_seconds INTEGER NOT NULL DEFAULT 10")
        # Additive battery telemetry fields for older local databases.
        bank_columns={r[1] for r in c.execute("PRAGMA table_info(power_banks)")}
        for column,definition in (("battery_health_percent","INTEGER"),("health_status","TEXT NOT NULL DEFAULT 'unknown'"),("charging_status","TEXT NOT NULL DEFAULT 'unknown'")):
            if column not in bank_columns:
                c.execute(f"ALTER TABLE power_banks ADD COLUMN {column} {definition}")
        # Seed the standard packages for existing machines, without overwriting
        # manually configured prices for the same duration.
        for machine in c.execute("SELECT id FROM machines").fetchall():
            for duration,amount in ((15,300),(30,600),(60,800),(1440,2000)):
                exists=c.execute("SELECT 1 FROM pricing_rules WHERE machine_id=? AND duration_minutes=? AND active=1 LIMIT 1",(machine[0],duration)).fetchone()
                if not exists:
                    c.execute("INSERT INTO pricing_rules(id,machine_id,duration_minutes,amount_minor,currency,active) VALUES(?,?,?,?,'USD',1)",(str(uuid.uuid4()),machine[0],duration,amount))
        c.commit()

def audit(c, actor, actor_ref, action, entity_type, entity_id, metadata=None):
    c.execute("INSERT INTO audit_logs VALUES(?,?,?,?,?,?,?,?)",
        (str(uuid.uuid4()), actor, actor_ref, action, entity_type, entity_id, json.dumps(metadata or {}), now()))

def rowdict(row):
    return dict(row) if row else None

class APIError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message

class Handler(BaseHTTPRequestHandler):
    server_version = "JUICED/0.1"
    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

    def send_json(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def admin_authorized(self):
        """Admin APIs require a configured bearer token, except on loopback-only dev."""
        expected = os.getenv("JUICED_ADMIN_TOKEN", "").strip()
        supplied = self.headers.get("Authorization", "")
        if expected:
            return hmac.compare_digest(supplied, "Bearer " + expected)
        try:
            client_loopback = ipaddress.ip_address(self.client_address[0]).is_loopback
            bound_loopback = ipaddress.ip_address(self.server.server_address[0]).is_loopback
        except ValueError:
            return False
        return client_loopback and bound_loopback

    def require_admin(self, path):
        if path.startswith("/api/v1/admin/") and not self.admin_authorized():
            raise APIError(401, "Administrator authentication required")

    def body(self):
        n = int(self.headers.get("Content-Length", "0"))
        if n > 64_000: raise APIError(413, "Request body too large")
        self.request_body_raw = self.rfile.read(n) or b"{}"
        try: return json.loads(self.request_body_raw)
        except Exception: raise APIError(400, "Invalid JSON")

    def require_payment_device(self):
        expected = os.getenv("JUICED_PAYMENT_DEVICE_TOKEN", "").strip()
        if len(expected) < 32:
            raise APIError(503, "Payment-device authentication is not configured")
        supplied = self.headers.get("Authorization", "")
        if not hmac.compare_digest(supplied, "Bearer " + expected):
            raise APIError(401, "Payment device authentication required")

    def do_GET(self):
        try:
            path = urlparse(self.path).path
            if path.startswith("/uploads/ads/"):
                name=Path(path).name
                if not name or name != path.rsplit("/",1)[-1]: raise APIError(404,"File not found")
                media=ROOT/"uploads"/"ads"/name
                if not media.is_file(): raise APIError(404,"File not found")
                content=media.read_bytes(); mime=mimetypes.guess_type(name)[0] or "application/octet-stream"
                self.send_response(200); self.send_header("Content-Type",mime); self.send_header("Content-Length",str(len(content)))
                self.send_header("X-Content-Type-Options","nosniff"); self.send_header("Cache-Control","public, max-age=3600")
                self.end_headers(); self.wfile.write(content); return
            self.require_admin(path)
            if path == "/health":
                return self.send_json(200, {"service":"juiced-api","status":"ok","hardware_enabled":HARDWARE_ENABLED})
            if path.startswith("/api/v1/rentals/"):
                rid = path.rsplit("/",1)[-1]
                with db() as c: r = c.execute("SELECT id rental_id,status,amount_minor,currency,machine_id,duration_minutes,created_at,paid_at,returned_at FROM rentals WHERE id=?", (rid,)).fetchone()
                if not r: raise APIError(404, "Rental not found")
                return self.send_json(200, rowdict(r))
            if path.startswith("/api/v1/machines/") and path.endswith("/pricing"):
                public_code = path.split("/")[4]
                with db() as c:
                    m = c.execute("SELECT id,public_code,display_name,status FROM machines WHERE public_code=? AND status!='disabled'", (public_code,)).fetchone()
                    if not m: raise APIError(404, "Machine not found or disabled")
                    prices = [rowdict(r) for r in c.execute("SELECT id,duration_minutes,amount_minor,currency,active FROM pricing_rules WHERE machine_id=? AND active=1 ORDER BY duration_minutes", (m["id"],))]
                return self.send_json(200, {"machine":rowdict(m),"pricing":prices})
            if path == "/api/v1/kiosk/ads":
                code=parse_qs(urlparse(self.path).query).get("machine",[""])[0].strip()
                if not code: raise APIError(400,"machine is required")
                stamp=now()
                with db() as c:
                    machine=c.execute("SELECT id FROM machines WHERE public_code=? AND status!='disabled'",(code,)).fetchone()
                    if not machine: raise APIError(404,"Machine not found")
                    rows=[rowdict(r) for r in c.execute("""SELECT ca.id,ca.name,ca.creative_url,ca.creative_type,ca.target_url,ca.duration_seconds
                        FROM campaigns ca JOIN campaign_targets ct ON ct.campaign_id=ca.id
                        WHERE ct.machine_id=? AND ca.status IN ('active','scheduled')
                        AND (ca.starts_at IS NULL OR ca.starts_at<=?) AND (ca.ends_at IS NULL OR ca.ends_at>?)
                        ORDER BY ca.created_at DESC LIMIT 10""",(machine["id"],stamp,stamp))]
                # Only serve HTTPS creatives/targets; kiosk treats all creative URLs as data, never executable markup.
                rows=[r for r in rows if r.get("creative_url") and (r["creative_url"].startswith("https://") or r["creative_url"].startswith("/uploads/ads/"))]
                return self.send_json(200,{"items":rows,"count":len(rows)})
            if path == "/api/v1/admin/overview":
                with db() as c:
                    counts = {r["status"]:r["n"] for r in c.execute("SELECT status,COUNT(*) n FROM rentals GROUP BY status")}
                    machines = [rowdict(r) for r in c.execute("SELECT public_code,display_name,status,adapter_type,last_seen_at FROM machines ORDER BY public_code")]
                    totals = c.execute("SELECT COUNT(*) rentals, COALESCE(SUM(amount_minor),0) gross_minor FROM rentals WHERE status IN ('paid','active','returned')").fetchone()
                return self.send_json(200, {"rental_counts":counts,"machines":machines,"paid_rentals":totals["rentals"],"gross_minor":totals["gross_minor"],"currency":"USD","hardware_enabled":HARDWARE_ENABLED})
            if path == "/api/v1/admin/locations":
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("""SELECT l.id,l.name,l.timezone,l.status,
                        COUNT(DISTINCT m.id) machine_count,
                        COUNT(DISTINCT b.id) bank_count,
                        COUNT(DISTINCT r.id) rental_count,
                        COALESCE(SUM(CASE WHEN r.status IN ('paid','active','returned') THEN r.amount_minor ELSE 0 END),0) gross_minor
                        FROM locations l LEFT JOIN machines m ON m.location_id=l.id
                        LEFT JOIN power_banks b ON b.machine_id=m.id
                        LEFT JOIN rentals r ON r.machine_id=m.id
                        GROUP BY l.id ORDER BY l.name COLLATE NOCASE""")]
                return self.send_json(200,{"items":rows,"count":len(rows)})
            if path == "/api/v1/admin/machines":
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("""SELECT m.id,m.public_code,m.display_name,m.status,m.adapter_type,m.last_seen_at,
                        l.id location_id,l.name location_name,COUNT(DISTINCT b.id) bank_count,COUNT(DISTINCT r.id) rental_count
                        FROM machines m LEFT JOIN locations l ON l.id=m.location_id
                        LEFT JOIN power_banks b ON b.machine_id=m.id LEFT JOIN rentals r ON r.machine_id=m.id
                        GROUP BY m.id ORDER BY m.public_code""")]
                return self.send_json(200,{"items":rows,"count":len(rows),"hardware_control_enabled":False})
            if path == "/api/v1/admin/banks":
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("""SELECT b.id,b.serial_number,b.model,b.status,b.battery_percent,b.battery_health_percent,b.health_status,b.charging_status,b.firmware_version,b.slot_number,b.last_seen_at,m.public_code machine_code
                        FROM power_banks b LEFT JOIN machines m ON m.id=b.machine_id ORDER BY b.serial_number""")]
                return self.send_json(200, {"items":rows,"count":len(rows),"hardware_control_enabled":False})
            if path == "/api/v1/admin/battery-health":
                cutoff = datetime.now(timezone.utc) - timedelta(minutes=10)
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("SELECT serial_number,status,battery_percent,battery_health_percent,health_status,charging_status,last_seen_at FROM power_banks")]
                stale = 0
                for bank in rows:
                    stamp = bank.get("last_seen_at")
                    try:
                        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00")) if stamp else None
                        if parsed is None or parsed.tzinfo is None or parsed < cutoff:
                            stale += 1
                    except (TypeError, ValueError):
                        stale += 1
                result = {
                    "total_banks": len(rows),
                    "low_battery": sum(1 for b in rows if b.get("battery_percent") is not None and b["battery_percent"] <= 20 and b["status"] != "rented"),
                    "low_health": sum(1 for b in rows if b.get("battery_health_percent") is not None and b["battery_health_percent"] <= 70),
                    "stale_telemetry": stale,
                    "unknown_battery": sum(1 for b in rows if b.get("battery_percent") is None),
                    "in_use": sum(1 for b in rows if b["status"] == "rented"),
                    "charging": sum(1 for b in rows if b.get("charging_status") == "charging"),
                    "hardware_control_enabled": False,
                    "telemetry_trust": "unverified_development_data",
                    "stale_after_minutes": 10
                }
                return self.send_json(200, result)
            if path == "/api/v1/admin/rentals":
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("""SELECT r.id rental_id,r.status,r.amount_minor,r.currency,r.duration_minutes,r.created_at,r.paid_at,m.public_code machine_code
                        FROM rentals r JOIN machines m ON m.id=r.machine_id ORDER BY r.created_at DESC LIMIT 100""")]
                return self.send_json(200, {"items":rows,"limit":100})
            if path == "/api/v1/admin/customers":
                with db() as c:
                    rows=[rowdict(r) for r in c.execute("""SELECT cu.id,cu.customer_ref,cu.display_name,cu.email,cu.phone,cu.status,cu.created_at,
                        COUNT(r.id) rental_count,COALESCE(SUM(CASE WHEN r.status IN ('paid','active','returned') THEN r.amount_minor ELSE 0 END),0) spend_minor
                        FROM customers cu LEFT JOIN rentals r ON r.customer_ref=cu.customer_ref GROUP BY cu.id ORDER BY cu.created_at DESC LIMIT 500""")]
                return self.send_json(200,{"items":rows,"count":len(rows)})
            if path.startswith("/api/v1/admin/customers/") and path.endswith("/rentals"):
                cref=path.split("/")[-2]
                with db() as c:
                    rows=[rowdict(r) for r in c.execute("""SELECT r.id rental_id,r.status,r.amount_minor,r.currency,r.duration_minutes,r.created_at,r.paid_at,r.returned_at,m.public_code machine_code
                        FROM rentals r JOIN machines m ON m.id=r.machine_id WHERE r.customer_ref=? ORDER BY r.created_at DESC LIMIT 200""",(cref,))]
                return self.send_json(200,{"items":rows,"count":len(rows)})
            if path == "/api/v1/admin/campaigns":
                with db() as c:
                    rows=[rowdict(r) for r in c.execute("""SELECT ca.*,
                        (SELECT COUNT(*) FROM campaign_targets ct WHERE ct.campaign_id=ca.id) machine_count,
                        (SELECT COUNT(*) FROM ad_events ae WHERE ae.campaign_id=ca.id AND ae.event_type='impression') impressions,
                        (SELECT COUNT(*) FROM ad_events ae WHERE ae.campaign_id=ca.id AND ae.event_type='click') clicks
                        FROM campaigns ca ORDER BY ca.created_at DESC""")]
                return self.send_json(200,{"items":rows,"count":len(rows)})
            if path == "/api/v1/admin/reports":
                params=parse_qs(urlparse(self.path).query)
                start=params.get('start',[None])[0]; end=params.get('end',[None])[0]
                if bool(start)!=bool(end): raise APIError(400,"start and end must be supplied together")
                where=""; args=[]
                if start and end:
                    where=" AND r.created_at>=? AND r.created_at<?"; args=[start,end]
                with db() as c:
                    totals=rowdict(c.execute("""SELECT COUNT(*) rental_count,
                        SUM(CASE WHEN r.status IN ('paid','active','returned') THEN 1 ELSE 0 END) paid_rental_count,
                        COALESCE(SUM(CASE WHEN r.status IN ('paid','active','returned') THEN r.amount_minor ELSE 0 END),0) gross_minor
                        FROM rentals r WHERE 1=1"""+where,args).fetchone())
                    by_location=[rowdict(r) for r in c.execute("""SELECT l.id location_id,l.name,COUNT(r.id) rental_count,
                        COALESCE(SUM(CASE WHEN r.status IN ('paid','active','returned') THEN r.amount_minor ELSE 0 END),0) gross_minor
                        FROM locations l LEFT JOIN machines m ON m.location_id=l.id LEFT JOIN rentals r ON r.machine_id=m.id"""+where+" GROUP BY l.id ORDER BY gross_minor DESC",args)]
                    bank_status={r['status']:r['n'] for r in c.execute("SELECT status,COUNT(*) n FROM power_banks GROUP BY status")}
                    rental_status={r['status']:r['n'] for r in c.execute("SELECT status,COUNT(*) n FROM rentals GROUP BY status")}
                    campaign_stats=[rowdict(r) for r in c.execute("""SELECT ca.id,ca.name,
                        SUM(CASE WHEN ae.event_type='impression' THEN 1 ELSE 0 END) impressions,
                        SUM(CASE WHEN ae.event_type='click' THEN 1 ELSE 0 END) clicks
                        FROM campaigns ca LEFT JOIN ad_events ae ON ae.campaign_id=ca.id GROUP BY ca.id ORDER BY ca.name""")]
                return self.send_json(200,{"period":{"start":start,"end":end},"totals":totals,"locations":by_location,"bank_status":bank_status,"rental_status":rental_status,"campaigns":campaign_stats,"currency":"USD"})
            if path == "/api/v1/admin/maintenance":
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("""SELECT x.id,x.category,x.description,x.status,x.priority,x.created_at,x.resolved_at,
                        m.public_code machine_code,m.display_name machine_name FROM maintenance_records x
                        JOIN machines m ON m.id=x.machine_id ORDER BY CASE x.status WHEN 'open' THEN 0 ELSE 1 END,x.created_at DESC LIMIT 200""")]
                return self.send_json(200,{"items":rows,"count":len(rows)})
            if path == "/api/v1/admin/support-cases":
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("""SELECT s.id,s.rental_id,s.contact_ref,s.category,s.description,s.status,s.priority,s.created_at,s.updated_at,
                        m.public_code machine_code FROM support_cases s LEFT JOIN machines m ON m.id=s.machine_id
                        ORDER BY CASE s.status WHEN 'open' THEN 0 WHEN 'in_progress' THEN 1 ELSE 2 END,s.created_at DESC LIMIT 200""")]
                return self.send_json(200,{"items":rows,"count":len(rows)})
            if path == "/api/v1/admin/audit":
                raw_limit = parse_qs(urlparse(self.path).query).get("limit", ["50"])[0]
                try: limit = max(1, min(200, int(raw_limit)))
                except ValueError: raise APIError(400, "limit must be an integer from 1 to 200")
                with db() as c:
                    rows = [rowdict(r) for r in c.execute("""SELECT id,actor_type,actor_ref,action,entity_type,entity_id,metadata,created_at
                        FROM audit_logs ORDER BY created_at DESC LIMIT ?""", (limit,))]
                for item in rows:
                    try: item["metadata"] = json.loads(item["metadata"])
                    except (TypeError, ValueError): item["metadata"] = {}
                return self.send_json(200, {"items":rows,"limit":limit})
            if path == "/kiosk":
                html=(ROOT/"kiosk.html").read_bytes()
                self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(html))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(html); return
            if path == "/":
                html=(ROOT/"dashboard.html").read_bytes()
                self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(html))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(html); return
            raise APIError(404, "Route not found")
        except APIError as e: self.send_json(e.status, {"error":e.message})
        except Exception: self.send_json(500, {"error":"Internal server error"})

    def do_POST(self):
        try:
            path = urlparse(self.path).path
            self.require_admin(path)
            if path == "/api/v1/admin/ads/upload":
                length=int(self.headers.get("Content-Length","0"))
                if length < 1: raise APIError(400,"Choose a file to upload")
                if length > 50*1024*1024: raise APIError(413,"File exceeds the 50 MB limit")
                mime=self.headers.get("Content-Type","").split(";",1)[0].strip().lower()
                allowed={"image/jpeg":"jpg","image/png":"png","image/webp":"webp","image/gif":"gif","video/mp4":"mp4","video/webm":"webm","application/pdf":"pdf"}
                if mime not in allowed: raise APIError(415,"Supported files: JPG, PNG, WEBP, GIF, MP4, WEBM, PDF")
                raw=self.rfile.read(length)
                if len(raw)!=length: raise APIError(400,"Upload was incomplete")
                if mime.startswith("image/") and not raw.startswith((b"\xff\xd8\xff",b"\x89PNG\r\n\x1a\n",b"GIF87a",b"GIF89a",b"RIFF")):
                    raise APIError(415,"The file content does not match its image type")
                if mime=="application/pdf" and not raw.startswith(b"%PDF-"): raise APIError(415,"Invalid PDF file")
                if mime=="video/mp4" and b"ftyp" not in raw[:32]: raise APIError(415,"Invalid MP4 file")
                ext=allowed[mime]; filename=f"{uuid.uuid4().hex}.{ext}"; folder=ROOT/"uploads"/"ads"; folder.mkdir(parents=True,exist_ok=True)
                (folder/filename).write_bytes(raw)
                media_type="video" if mime.startswith("video/") else ("file" if mime=="application/pdf" else "image")
                return self.send_json(201,{"url":"/uploads/ads/"+filename,"media_type":media_type,"content_type":mime,"size_bytes":len(raw)})
            data = self.body()
            if path == "/api/v1/admin/customers":
                cref=str(data.get("customer_ref","")).strip(); name=str(data.get("display_name","")).strip() or None
                email=str(data.get("email","")).strip().lower() or None; phone=str(data.get("phone","")).strip() or None
                if not cref or len(cref)>120 or (email and (len(email)>254 or "@" not in email)) or (name and len(name)>120) or (phone and len(phone)>40):
                    raise APIError(400,"Valid customer_ref is required; optional name, email, and phone must be valid lengths")
                with db() as c:
                    if c.execute("SELECT 1 FROM customers WHERE customer_ref=?",(cref,)).fetchone(): raise APIError(409,"Customer already exists")
                    cid=str(uuid.uuid4()); stamp=now()
                    c.execute("INSERT INTO customers(id,customer_ref,display_name,email,phone,created_at) VALUES(?,?,?,?,?,?)",(cid,cref,name,email,phone,stamp))
                    audit(c,"admin_local",None,"customer.created","customer",cid,{"customer_ref":cref}); c.commit()
                return self.send_json(201,{"customer_id":cid,"customer_ref":cref,"status":"active","created_at":stamp})
            if path == "/api/v1/admin/campaigns":
                name=str(data.get("name","")).strip(); creative_url=str(data.get("creative_url","")).strip() or None
                creative_type=str(data.get("creative_type","image")).strip().lower(); target_url=str(data.get("target_url","")).strip() or None
                duration_seconds=data.get("duration_seconds",10)
                starts=str(data.get("starts_at","")).strip() or None; ends=str(data.get("ends_at","")).strip() or None
                machine_codes=data.get("machine_codes",[]); status=str(data.get("status","draft")).strip().lower()
                if not name or len(name)>120 or creative_type not in ("image","video","file","html") or status not in ("draft","scheduled","active","paused","completed") or not isinstance(machine_codes,list) or len(machine_codes)>500:
                    raise APIError(400,"Valid campaign name, creative type, status, and machine_codes list are required")
                if isinstance(duration_seconds,bool) or not isinstance(duration_seconds,int) or not 1<=duration_seconds<=3600:
                    raise APIError(400,"duration_seconds must be a whole number from 1 to 3600")
                if starts and ends and ends<=starts: raise APIError(400,"ends_at must be after starts_at")
                if creative_url and (len(creative_url)>2048 or not (creative_url.startswith("https://") or creative_url.startswith("/uploads/ads/"))):
                    raise APIError(400,"Creative must be an HTTPS URL or an uploaded JUICED media file")
                if target_url and (len(target_url)>2048 or not target_url.startswith("https://")):
                    raise APIError(400,"target_url must be an HTTPS URL no longer than 2048 characters")
                with db() as c:
                    ids=[]
                    for code in machine_codes:
                        m=c.execute("SELECT id FROM machines WHERE public_code=? AND status!='disabled'",(str(code).strip(),)).fetchone()
                        if not m: raise APIError(404,"Campaign target machine not found: "+str(code))
                        ids.append(m['id'])
                    cid=str(uuid.uuid4()); stamp=now()
                    c.execute("INSERT INTO campaigns(id,name,creative_url,creative_type,target_url,starts_at,ends_at,duration_seconds,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(cid,name,creative_url,creative_type,target_url,starts,ends,duration_seconds,status,stamp))
                    c.executemany("INSERT INTO campaign_targets(campaign_id,machine_id) VALUES(?,?)",[(cid,mid) for mid in set(ids)])
                    audit(c,"admin_local",None,"campaign.created","campaign",cid,{"name":name,"targets":len(set(ids))}); c.commit()
                return self.send_json(201,{"campaign_id":cid,"name":name,"status":status,"duration_seconds":duration_seconds,"machine_count":len(set(ids))})
            if path.startswith("/api/v1/admin/campaigns/") and path.endswith("/status"):
                cid=path.split("/")[-2]; status=str(data.get("status","")).strip().lower()
                if status not in ("draft","scheduled","active","paused","completed"): raise APIError(400,"Invalid campaign status")
                with db() as c:
                    if not c.execute("SELECT 1 FROM campaigns WHERE id=?",(cid,)).fetchone(): raise APIError(404,"Campaign not found")
                    c.execute("UPDATE campaigns SET status=? WHERE id=?",(status,cid)); audit(c,"admin_local",None,"campaign.status_changed","campaign",cid,{"status":status}); c.commit()
                return self.send_json(200,{"campaign_id":cid,"status":status})
            if path == "/api/v1/admin/ad-events":
                cid=str(data.get("campaign_id","")).strip(); code=str(data.get("machine_code","")).strip(); event=str(data.get("event_type","")).strip().lower()
                if event not in ("impression","click"): raise APIError(400,"event_type must be impression or click")
                with db() as c:
                    camp=c.execute("SELECT id,status,starts_at,ends_at FROM campaigns WHERE id=?",(cid,)).fetchone()
                    machine=c.execute("SELECT id FROM machines WHERE public_code=?",(code,)).fetchone()
                    if not camp or not machine: raise APIError(404,"Campaign or machine not found")
                    if not c.execute("SELECT 1 FROM campaign_targets WHERE campaign_id=? AND machine_id=?",(cid,machine['id'])).fetchone(): raise APIError(403,"Machine is not targeted by this campaign")
                    if camp['status']!='active': raise APIError(409,"Campaign is not active")
                    stamp=now()
                    if camp['starts_at'] and stamp<camp['starts_at']: raise APIError(409,"Campaign has not started")
                    if camp['ends_at'] and stamp>=camp['ends_at']: raise APIError(409,"Campaign has ended")
                    eid=str(uuid.uuid4()); c.execute("INSERT INTO ad_events(id,campaign_id,machine_id,event_type,occurred_at,session_ref) VALUES(?,?,?,?,?,?)",(eid,cid,machine['id'],event,stamp,str(data.get('session_ref',''))[:120] or None)); c.commit()
                return self.send_json(201,{"event_id":eid,"event_type":event,"occurred_at":stamp})
            if path == "/api/v1/admin/inventory/status":
                serial=str(data.get("serial_number","")).strip(); status=str(data.get("status","")).strip().lower()
                if status not in ("available","rented","maintenance","retired","missing"): raise APIError(400,"Invalid inventory status")
                with db() as c:
                    bank=c.execute("SELECT id FROM power_banks WHERE serial_number=?",(serial,)).fetchone()
                    if not bank: raise APIError(404,"Power bank not found")
                    c.execute("UPDATE power_banks SET status=? WHERE id=?",(status,bank['id'])); audit(c,"admin_local",None,"bank.status_changed","power_bank",bank['id'],{"status":status}); c.commit()
                return self.send_json(200,{"serial_number":serial,"status":status,"hardware_control_enabled":False})
            if path.startswith("/api/v1/admin/rentals/") and path.endswith("/extension-quote"):
                rid=path.split("/")[-2]; minutes=data.get("extension_minutes")
                if not isinstance(minutes,int) or minutes<1 or minutes>10080: raise APIError(400,"extension_minutes must be 1 to 10080")
                from rental_policy import extension_quote
                with db() as c:
                    rental=c.execute("SELECT id,status,amount_minor,duration_minutes,currency FROM rentals WHERE id=?",(rid,)).fetchone()
                    if not rental: raise APIError(404,"Rental not found")
                    if rental['status'] not in ('paid','active'): raise APIError(409,"Only paid or active rentals can be extended")
                    quote=extension_quote(rental['amount_minor'],rental['duration_minutes'],minutes)
                    eid=str(uuid.uuid4()); stamp=now()
                    c.execute("INSERT INTO rental_extensions(id,rental_id,added_minutes,amount_minor,currency,status,created_at) VALUES(?,?,?,?,?,'quoted',?)",(eid,rid,minutes,quote['amount_minor'],rental['currency'],stamp)); c.commit()
                return self.send_json(201,{"extension_id":eid,"rental_id":rid,"extension_minutes":minutes,"amount_minor":quote['amount_minor'],"currency":rental['currency'],"status":"quoted","note":"Quote only; live payment and expiry update are not connected."})
            if path == "/api/v1/admin/rentals/overdue-preview":
                from rental_policy import OverduePolicy, overdue_quote
                expires=str(data.get("expires_at","")).strip(); as_of=str(data.get("as_of",now())).strip()
                grace=data.get("grace_minutes",5); fee=data.get("fee_minor",300); interval=data.get("interval_minutes",60); cap=data.get("cap_minor",1500)
                try: policy=OverduePolicy(grace_minutes=grace,late_fee_minor=fee,late_fee_interval_minutes=interval,max_late_fee_minor=cap); result=overdue_quote(expires,as_of,policy)
                except (ValueError,TypeError): raise APIError(400,"Invalid overdue policy or timestamps")
                return self.send_json(200,{"preview":result,"note":"Estimate only; no customer charge is created."})
            if path == "/api/v1/admin/maintenance":
                machine_code=str(data.get("machine_code","")).strip()
                category=str(data.get("category","")).strip()
                description=str(data.get("description","")).strip()
                priority=str(data.get("priority","normal")).strip().lower()
                if not machine_code or not category or len(category)>60 or not description or len(description)>2000 or priority not in ("low","normal","high","urgent"):
                    raise APIError(400,"machine_code, category, description (up to 2000 chars), and valid priority are required")
                with db() as c:
                    machine=c.execute("SELECT id FROM machines WHERE public_code=?",(machine_code,)).fetchone()
                    if not machine: raise APIError(404,"Machine not found")
                    mid=str(uuid.uuid4()); created=now()
                    c.execute("INSERT INTO maintenance_records(id,machine_id,category,description,status,priority,created_at) VALUES(?,?,?,?,?,?,?)",
                              (mid,machine["id"],category,description,"open",priority,created))
                    audit(c,"admin_local",None,"maintenance.created","maintenance",mid,{"machine_code":machine_code,"category":category,"priority":priority})
                    c.commit()
                return self.send_json(201,{"maintenance_id":mid,"machine_code":machine_code,"status":"open","priority":priority,"created_at":created})
            if path.startswith("/api/v1/admin/maintenance/") and path.endswith("/resolve"):
                mid=path.split("/")[-2]
                with db() as c:
                    record=c.execute("SELECT id,status FROM maintenance_records WHERE id=?",(mid,)).fetchone()
                    if not record: raise APIError(404,"Maintenance record not found")
                    if record["status"]=="resolved": raise APIError(409,"Maintenance record is already resolved")
                    resolved=now(); c.execute("UPDATE maintenance_records SET status='resolved',resolved_at=? WHERE id=?",(resolved,mid))
                    audit(c,"admin_local",None,"maintenance.resolved","maintenance",mid,{})
                    c.commit()
                return self.send_json(200,{"maintenance_id":mid,"status":"resolved","resolved_at":resolved})
            if path == "/api/v1/admin/support-cases":
                category=str(data.get("category","")).strip()
                description=str(data.get("description","")).strip()
                rental_id=str(data.get("rental_id","")).strip() or None
                machine_code=str(data.get("machine_code","")).strip()
                contact_ref=str(data.get("contact_ref","")).strip() or None
                priority=str(data.get("priority","normal")).strip().lower()
                if not category or len(category)>60 or not description or len(description)>4000 or priority not in ("low","normal","high","urgent"):
                    raise APIError(400,"category, description (up to 4000 chars), and valid priority are required")
                with db() as c:
                    machine=None
                    if machine_code:
                        machine=c.execute("SELECT id FROM machines WHERE public_code=?",(machine_code,)).fetchone()
                        if not machine: raise APIError(404,"Machine not found")
                    if rental_id and not c.execute("SELECT 1 FROM rentals WHERE id=?",(rental_id,)).fetchone(): raise APIError(404,"Rental not found")
                    sid=str(uuid.uuid4()); stamp=now()
                    c.execute("INSERT INTO support_cases(id,rental_id,machine_id,contact_ref,category,description,status,priority,created_at,updated_at) VALUES(?,?,?,?,?,?,'open',?,?,?)",
                              (sid,rental_id,machine["id"] if machine else None,contact_ref,category,description,priority,stamp,stamp))
                    audit(c,"admin_local",None,"support_case.created","support_case",sid,{"category":category,"priority":priority})
                    c.commit()
                return self.send_json(201,{"case_id":sid,"status":"open","priority":priority,"created_at":stamp})
            if path.startswith("/api/v1/admin/support-cases/") and path.endswith("/status"):
                sid=path.split("/")[-2]; status=str(data.get("status","")).strip().lower()
                if status not in ("open","in_progress","resolved","closed"):
                    raise APIError(400,"status must be open, in_progress, resolved, or closed")
                with db() as c:
                    case=c.execute("SELECT id FROM support_cases WHERE id=?",(sid,)).fetchone()
                    if not case: raise APIError(404,"Support case not found")
                    stamp=now(); c.execute("UPDATE support_cases SET status=?,updated_at=? WHERE id=?",(status,stamp,sid))
                    audit(c,"admin_local",None,"support_case.status_changed","support_case",sid,{"status":status})
                    c.commit()
                return self.send_json(200,{"case_id":sid,"status":status,"updated_at":stamp})
            if path == "/api/v1/admin/locations":
                name=str(data.get("name","")).strip()
                timezone_name=str(data.get("timezone","America/Chicago")).strip()
                if not name or len(name)>120: raise APIError(400,"name is required and must be 120 characters or fewer")
                if not timezone_name or len(timezone_name)>80: raise APIError(400,"timezone must be 1 to 80 characters")
                with db() as c:
                    if c.execute("SELECT 1 FROM locations WHERE lower(name)=lower(?)",(name,)).fetchone():
                        raise APIError(409,"A location with this name already exists")
                    lid=str(uuid.uuid4())
                    c.execute("INSERT INTO locations(id,name,timezone,status) VALUES(?,?,?,'active')",(lid,name,timezone_name))
                    audit(c,"admin_local",None,"location.created","location",lid,{"name":name,"timezone":timezone_name})
                    c.commit()
                return self.send_json(201,{"location_id":lid,"name":name,"timezone":timezone_name,"status":"active"})
            if path == "/api/v1/admin/machines/register":
                code=str(data.get("public_code","")).strip().upper()
                name=str(data.get("display_name","")).strip()
                location_id=str(data.get("location_id","")).strip() or None
                if not code or len(code)>40 or not all(ch.isalnum() or ch in "-_" for ch in code):
                    raise APIError(400,"public_code must be 1-40 letters, numbers, hyphens, or underscores")
                if not name or len(name)>120: raise APIError(400,"display_name is required and must be 120 characters or fewer")
                with db() as c:
                    if location_id and not c.execute("SELECT 1 FROM locations WHERE id=? AND status='active'",(location_id,)).fetchone():
                        raise APIError(404,"Active location not found")
                    if c.execute("SELECT 1 FROM machines WHERE public_code=?",(code,)).fetchone():
                        raise APIError(409,"A machine with this public_code already exists")
                    mid=str(uuid.uuid4())
                    c.execute("INSERT INTO machines(id,public_code,display_name,location_id,status,adapter_type) VALUES(?,?,?,?,'offline','disabled')",(mid,code,name,location_id))
                    for duration,amount in ((15,300),(30,600),(60,800),(1440,2000)):
                        c.execute("INSERT INTO pricing_rules(id,machine_id,duration_minutes,amount_minor,currency,active) VALUES(?,?,?,?,'USD',1)",(str(uuid.uuid4()),mid,duration,amount))
                    audit(c,"admin_local",None,"machine.registered","machine",mid,{"public_code":code,"display_name":name,"location_id":location_id,"default_pricing_seeded":True})
                    c.commit()
                return self.send_json(201,{"machine_id":mid,"public_code":code,"display_name":name,"location_id":location_id,"status":"offline","adapter_type":"disabled","hardware_control_enabled":False})
            if path.startswith("/api/v1/admin/locations/") and path.endswith("/update"):
                lid=path.split("/")[-2]; name=str(data.get("name","")).strip(); tz=str(data.get("timezone","America/Chicago")).strip(); status=str(data.get("status","active")).strip().lower()
                if not name or len(name)>120 or not tz or len(tz)>80 or status not in ("active","inactive"): raise APIError(400,"Valid name, timezone, and active/inactive status are required")
                with db() as c:
                    if not c.execute("SELECT 1 FROM locations WHERE id=?",(lid,)).fetchone(): raise APIError(404,"Location not found")
                    duplicate=c.execute("SELECT 1 FROM locations WHERE lower(name)=lower(?) AND id!=?",(name,lid)).fetchone()
                    if duplicate: raise APIError(409,"Another location already uses this name")
                    c.execute("UPDATE locations SET name=?,timezone=?,status=? WHERE id=?",(name,tz,status,lid)); audit(c,"admin_local",None,"location.updated","location",lid,{"name":name,"timezone":tz,"status":status}); c.commit()
                return self.send_json(200,{"location_id":lid,"name":name,"timezone":tz,"status":status})
            if path.startswith("/api/v1/admin/machines/") and path.endswith("/assign"):
                machine_id=path.split("/")[-2]; location_id=str(data.get("location_id","")).strip() or None
                with db() as c:
                    if not c.execute("SELECT 1 FROM machines WHERE id=?",(machine_id,)).fetchone(): raise APIError(404,"Machine not found")
                    if location_id and not c.execute("SELECT 1 FROM locations WHERE id=? AND status='active'",(location_id,)).fetchone(): raise APIError(404,"Active location not found")
                    c.execute("UPDATE machines SET location_id=? WHERE id=?",(location_id,machine_id)); audit(c,"admin_local",None,"machine.location_assigned","machine",machine_id,{"location_id":location_id}); c.commit()
                return self.send_json(200,{"machine_id":machine_id,"location_id":location_id})
            if path == "/api/v1/admin/banks/assign":
                serial=str(data.get("serial_number"," ")).strip(); machine_code=str(data.get("machine_code","")).strip(); slot=data.get("slot_number")
                if not serial or (slot is not None and (not isinstance(slot,int) or slot<1)):
                    raise APIError(400,"serial_number and a positive slot_number (or null) are required")
                with db() as c:
                    bank=c.execute("SELECT id,machine_id,slot_number FROM power_banks WHERE serial_number=?",(serial,)).fetchone()
                    if not bank: raise APIError(404,"Power bank not found")
                    machine=None
                    if machine_code:
                        machine=c.execute("SELECT id FROM machines WHERE public_code=?",(machine_code,)).fetchone()
                        if not machine: raise APIError(404,"Machine not found")
                    machine_id=machine["id"] if machine else None
                    if machine_id and slot is not None:
                        clash=c.execute("SELECT serial_number FROM power_banks WHERE machine_id=? AND slot_number=? AND id!=?",(machine_id,slot,bank["id"])).fetchone()
                        if clash: raise APIError(409,"That machine slot is already assigned to another bank")
                    c.execute("UPDATE power_banks SET machine_id=?,slot_number=? WHERE id=?",(machine_id,slot,bank["id"]))
                    audit(c,"admin_local",None,"bank.slot_assigned","power_bank",bank["id"],{"machine_code":machine_code or None,"slot_number":slot}); c.commit()
                return self.send_json(200,{"serial_number":serial,"machine_code":machine_code or None,"slot_number":slot,"hardware_control_enabled":False})
            if path == "/api/v1/admin/banks/assign":
                serial=str(data.get("serial_number"," ")).strip(); machine_code=str(data.get("machine_code","")).strip(); slot=data.get("slot_number")
                if not serial or (slot is not None and (not isinstance(slot,int) or slot<1)):
                    raise APIError(400,"serial_number and a positive slot_number (or null) are required")
                with db() as c:
                    bank=c.execute("SELECT id,machine_id,slot_number FROM power_banks WHERE serial_number=?",(serial,)).fetchone()
                    if not bank: raise APIError(404,"Power bank not found")
                    machine=None
                    if machine_code:
                        machine=c.execute("SELECT id FROM machines WHERE public_code=?",(machine_code,)).fetchone()
                        if not machine: raise APIError(404,"Machine not found")
                    machine_id=machine["id"] if machine else None
                    if machine_id and slot is not None:
                        clash=c.execute("SELECT serial_number FROM power_banks WHERE machine_id=? AND slot_number=? AND id!=?",(machine_id,slot,bank["id"])).fetchone()
                        if clash: raise APIError(409,"That machine slot is already assigned to another bank")
                    c.execute("UPDATE power_banks SET machine_id=?,slot_number=? WHERE id=?",(machine_id,slot,bank["id"]))
                    audit(c,"admin_local",None,"bank.slot_assigned","power_bank",bank["id"],{"machine_code":machine_code or None,"slot_number":slot}); c.commit()
                return self.send_json(200,{"serial_number":serial,"machine_code":machine_code or None,"slot_number":slot,"hardware_control_enabled":False})
            if path == "/api/v1/admin/banks/register":
                serial = str(data.get("serial_number","")).strip()
                model = str(data.get("model","")).strip()
                machine_code = str(data.get("machine_code","")).strip()
                slot = data.get("slot_number")
                if not serial or len(serial)>100 or not model or len(model)>100:
                    raise APIError(400,"serial_number and model are required")
                if slot is not None and (not isinstance(slot,int) or slot<1):
                    raise APIError(400,"slot_number must be a positive integer")
                with db() as c:
                    machine = None
                    if machine_code:
                        machine=c.execute("SELECT id FROM machines WHERE public_code=?",(machine_code,)).fetchone()
                        if not machine: raise APIError(404,"Machine not found")
                    existing=c.execute("SELECT id FROM power_banks WHERE serial_number=?",(serial,)).fetchone()
                    if existing:
                        c.execute("UPDATE power_banks SET model=?,machine_id=?,slot_number=? WHERE id=?",(model,machine["id"] if machine else None,slot,existing["id"]))
                        bank_id=existing["id"]; action="bank.updated"
                    else:
                        bank_id=str(uuid.uuid4())
                        c.execute("INSERT INTO power_banks(id,serial_number,model,machine_id,slot_number,status,created_at) VALUES(?,?,?,?,?,'available',?)",
                                  (bank_id,serial,model,machine["id"] if machine else None,slot,now()))
                        action="bank.registered"
                    audit(c,"admin_local",None,action,"power_bank",bank_id,{"serial_number":serial,"model":model,"machine_code":machine_code or None,"slot_number":slot})
                    c.commit()
                return self.send_json(200,{"bank_id":bank_id,"serial_number":serial,"model":model,"status":"available","hardware_control_enabled":False})
            if path == "/api/v1/admin/banks/heartbeat":
                serial=str(data.get("serial_number","")).strip()
                battery=data.get("battery_percent")
                firmware=str(data.get("firmware_version","")).strip() or None
                health=data.get("battery_health_percent")
                charging=str(data.get("charging_status","unknown")).strip().lower()
                health_status=str(data.get("health_status","unknown")).strip().lower()
                if health is not None and (not isinstance(health,int) or not 0<=health<=100):
                    raise APIError(400,"battery_health_percent must be an integer from 0 to 100")
                if charging not in ("charging","full","not_charging","unknown"):
                    raise APIError(400,"charging_status must be charging, full, not_charging, or unknown")
                if health_status not in ("good","fair","replace_soon","critical","unknown"):
                    raise APIError(400,"health_status must be good, fair, replace_soon, critical, or unknown")
                if not serial or not isinstance(battery,int) or not 0<=battery<=100:
                    raise APIError(400,"serial_number and integer battery_percent from 0 to 100 are required")
                with db() as c:
                    bank=c.execute("SELECT id FROM power_banks WHERE serial_number=?",(serial,)).fetchone()
                    if not bank: raise APIError(404,"Power bank is not registered")
                    c.execute("UPDATE power_banks SET battery_percent=?,battery_health_percent=COALESCE(?,battery_health_percent),health_status=?,charging_status=?,firmware_version=?,last_seen_at=? WHERE id=?",(battery,health,health_status,charging,firmware,now(),bank["id"]))
                    audit(c,"device","unverified","bank.telemetry.received","power_bank",bank["id"],{"battery_percent":battery,"battery_health_percent":health,"health_status":health_status,"charging_status":charging,"firmware_version":firmware,"source":"development_api_unverified"})
                    c.commit()
                return self.send_json(200,{"accepted":True,"serial_number":serial,"battery_percent":battery,"battery_health_percent":health,"health_status":health_status,"charging_status":charging,"note":"Development telemetry only; device identity is not authenticated."})
            if path == "/api/v1/admin/pricing":
                public_code = str(data.get("machine_code", "")).strip()
                duration = data.get("duration_minutes")
                amount = data.get("amount_minor")
                currency = str(data.get("currency", "USD")).upper()
                active = 1 if data.get("active", True) else 0
                if not public_code or not isinstance(duration, int) or duration < 1 or not isinstance(amount, int) or amount < 0 or len(currency) != 3:
                    raise APIError(400, "machine_code, positive integer duration_minutes, nonnegative integer amount_minor, and 3-letter currency are required")
                with db() as c:
                    m = c.execute("SELECT id FROM machines WHERE public_code=?", (public_code,)).fetchone()
                    if not m: raise APIError(404, "Machine not found")
                    existing = c.execute("SELECT id FROM pricing_rules WHERE machine_id=? AND duration_minutes=? AND currency=?", (m["id"], duration, currency)).fetchone()
                    if existing:
                        c.execute("UPDATE pricing_rules SET amount_minor=?,active=? WHERE id=?", (amount, active, existing["id"]))
                        rule_id = existing["id"]
                        action = "pricing.updated"
                    else:
                        rule_id = str(uuid.uuid4())
                        c.execute("INSERT INTO pricing_rules(id,machine_id,duration_minutes,amount_minor,currency,active) VALUES(?,?,?,?,?,?)", (rule_id,m["id"],duration,amount,currency,active))
                        action = "pricing.created"
                    audit(c,"admin_local",None,action,"pricing_rule",rule_id,{"machine_code":public_code,"duration_minutes":duration,"amount_minor":amount,"currency":currency,"active":bool(active)})
                    c.commit()
                return self.send_json(200,{"pricing_rule_id":rule_id,"machine_code":public_code,"duration_minutes":duration,"amount_minor":amount,"currency":currency,"active":bool(active)})
            if path.startswith("/api/v1/admin/pricing/") and path.endswith("/update"):
                rule_id=path.split("/")[-2]
                duration=data.get("duration_minutes"); amount=data.get("amount_minor"); active=1 if data.get("active",True) else 0
                if not isinstance(duration,int) or duration<1 or not isinstance(amount,int) or amount<0:
                    raise APIError(400,"Positive integer duration_minutes and nonnegative integer amount_minor are required")
                with db() as c:
                    rule=c.execute("SELECT id,machine_id FROM pricing_rules WHERE id=?",(rule_id,)).fetchone()
                    if not rule: raise APIError(404,"Pricing option not found")
                    duplicate=c.execute("SELECT id FROM pricing_rules WHERE machine_id=? AND duration_minutes=? AND currency='USD' AND id!=?",(rule["machine_id"],duration,rule_id)).fetchone()
                    if duplicate: raise APIError(409,"That machine already has a pricing option for this duration. Edit the existing option instead.")
                    c.execute("UPDATE pricing_rules SET duration_minutes=?,amount_minor=?,active=? WHERE id=?",(duration,amount,active,rule_id))
                    audit(c,"admin_local",None,"pricing.updated","pricing_rule",rule_id,{"duration_minutes":duration,"amount_minor":amount,"active":bool(active)})
                    c.commit()
                return self.send_json(200,{"pricing_rule_id":rule_id,"duration_minutes":duration,"amount_minor":amount,"active":bool(active)})
            if path.startswith("/api/v1/admin/pricing/") and path.endswith("/delete"):
                rule_id=path.split("/")[-2]
                with db() as c:
                    rule=c.execute("SELECT id FROM pricing_rules WHERE id=?",(rule_id,)).fetchone()
                    if not rule: raise APIError(404,"Pricing option not found")
                    if c.execute("SELECT 1 FROM quotes WHERE pricing_rule_id=? LIMIT 1",(rule_id,)).fetchone():
                        c.execute("UPDATE pricing_rules SET active=0 WHERE id=?",(rule_id,)); action="pricing.archived"
                    else:
                        c.execute("DELETE FROM pricing_rules WHERE id=?",(rule_id,)); action="pricing.deleted"
                    audit(c,"admin_local",None,action,"pricing_rule",rule_id,{})
                    c.commit()
                return self.send_json(200,{"pricing_rule_id":rule_id,"deleted":True})
            if path == "/api/v1/rentals/quote":
                machine = str(data.get("machine_id"," ")).strip()
                duration = data.get("duration_minutes")
                if not machine or not isinstance(duration, int) or isinstance(duration, bool) or duration < 1 or duration > 10080:
                    raise APIError(400, "machine_id and duration_minutes (1–10080 integer minutes) are required")
                with db() as c:
                    m = c.execute("SELECT id FROM machines WHERE id=? AND status!='disabled'",(machine,)).fetchone()
                    if not m: raise APIError(404,"Machine not found or disabled")
                    q = c.execute("SELECT * FROM pricing_rules WHERE machine_id=? AND active=1 AND duration_minutes=? LIMIT 1",(machine,duration)).fetchone()
                    if not q: raise APIError(404,"No active price for this duration")
                    qid, expiry = str(uuid.uuid4()), (datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()
                    c.execute("INSERT INTO quotes VALUES(?,?,?,?,?,?,?,0)",(qid,machine,q["id"],duration,q["amount_minor"],q["currency"],expiry))
                    audit(c,"system",None,"quote.created","quote",qid,{"machine_id":machine,"amount_minor":q["amount_minor"]})
                    c.commit()
                return self.send_json(201,{"quote_id":qid,"machine_id":machine,"amount_minor":q["amount_minor"],"currency":q["currency"],"duration_minutes":duration,"expires_at":expiry})
            if path == "/api/v1/rentals":
                key = self.headers.get("Idempotency-Key","").strip()
                if len(key)<8: raise APIError(400,"Idempotency-Key header of at least 8 characters is required")
                quote_id, customer = str(data.get("quote_id","")), str(data.get("customer_ref","")).strip()
                if not customer: raise APIError(400,"customer_ref is required")
                with db() as c:
                    old = c.execute("SELECT * FROM rentals WHERE idempotency_key=?",(key,)).fetchone()
                    if old:
                        if old["quote_id"] != quote_id or old["customer_ref"] != customer:
                            raise APIError(409, "Idempotency-Key was already used for a different rental request")
                        return self.send_json(200,self.rental_payload(old))
                    q = c.execute("SELECT * FROM quotes WHERE id=?",(quote_id,)).fetchone()
                    if not q: raise APIError(404,"Quote not found")
                    try:
                        quote_expiry = datetime.fromisoformat(q["expires_at"].replace("Z", "+00:00"))
                    except (TypeError, ValueError):
                        raise APIError(500, "Stored quote expiry is invalid")
                    if quote_expiry.tzinfo is None:
                        raise APIError(500, "Stored quote expiry must include a timezone")
                    if q["consumed"] or quote_expiry <= datetime.now(timezone.utc): raise APIError(409,"Quote expired or already used")
                    rid, created = str(uuid.uuid4()), now()
                    c.execute("INSERT INTO rentals VALUES(?,?,?,?,?,?,?,?,?,?,NULL,NULL)",(rid,customer,q["machine_id"],quote_id,"awaiting_payment",q["amount_minor"],q["currency"],q["duration_minutes"],key,created))
                    c.execute("INSERT OR IGNORE INTO customers(id,customer_ref,created_at) VALUES(?,?,?)",(str(uuid.uuid4()),customer,created))
                    c.execute("UPDATE quotes SET consumed=1 WHERE id=?",(quote_id,))
                    audit(c,"system",None,"rental.created","rental",rid,{"quote_id":quote_id})
                    c.commit()
                    r = c.execute("SELECT * FROM rentals WHERE id=?",(rid,)).fetchone()
                return self.send_json(201,self.rental_payload(r))
            if path == "/api/v1/terminal/connection-token":
                self.require_payment_device()
                from stripe_gateway import create_connection_token, StripeConfigurationError
                try:
                    token = create_connection_token()
                except StripeConfigurationError as exc:
                    raise APIError(503, str(exc))
                except Exception:
                    raise APIError(502, "Stripe Terminal connection-token request failed")
                return self.send_json(200, token)
            if path.endswith("/payment-intent") and path.startswith("/api/v1/rentals/"):
                self.require_payment_device()
                rid = path.split("/")[-2]
                with db() as c:
                    r=c.execute("SELECT * FROM rentals WHERE id=?",(rid,)).fetchone()
                    if not r: raise APIError(404,"Rental not found")
                    if r["status"]!="awaiting_payment": raise APIError(409,"Rental is not awaiting payment")
                    previous=c.execute("SELECT provider_ref,status,amount_minor,currency FROM stripe_payment_intents WHERE rental_id=?",(rid,)).fetchone()
                    if previous and (previous["amount_minor"] != r["amount_minor"] or previous["currency"] != r["currency"]):
                        raise APIError(409,"Stored PaymentIntent amount no longer matches rental")
                from stripe_gateway import create_payment_intent, StripeConfigurationError
                try:
                    intent = create_payment_intent(rid, r["amount_minor"], r["currency"])
                except StripeConfigurationError as exc:
                    raise APIError(503, str(exc))
                except Exception:
                    raise APIError(502, "Stripe PaymentIntent creation failed; retry safely with the same rental")
                if intent["amount"] != r["amount_minor"] or intent["currency"] != r["currency"].lower():
                    raise APIError(502, "Stripe returned an unexpected amount or currency")
                stamp=now()
                with db() as c:
                    previous=c.execute("SELECT provider_ref FROM stripe_payment_intents WHERE rental_id=?",(rid,)).fetchone()
                    if previous and previous["provider_ref"] != intent["id"]:
                        raise APIError(409,"A different Stripe PaymentIntent is already recorded for this rental")
                    c.execute("""INSERT INTO stripe_payment_intents(id,rental_id,provider_ref,status,amount_minor,currency,created_at,updated_at)
                        VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(rental_id) DO UPDATE SET status=excluded.status,updated_at=excluded.updated_at""",
                        (str(uuid.uuid4()),rid,intent["id"],intent["status"],r["amount_minor"],r["currency"],stamp,stamp))
                    audit(c,"payment_provider","stripe","payment_intent.created","rental",rid,{"payment_intent_id":intent["id"],"mode":"test"})
                    c.commit()
                return self.send_json(200,{"rental_id":rid,"payment_intent_id":intent["id"],"client_secret":intent["client_secret"],"amount_minor":r["amount_minor"],"currency":r["currency"],"status":intent["status"]})
            if path == "/api/v1/payments/webhooks/stripe":
                from stripe_gateway import verify_webhook, StripeConfigurationError
                try:
                    event=verify_webhook(self.request_body_raw,self.headers.get("Stripe-Signature",""))
                except StripeConfigurationError as exc:
                    raise APIError(503,str(exc))
                except Exception:
                    raise APIError(400,"Stripe webhook signature verification failed")
                event_type=event.get("type")
                event_id=event.get("id")
                if event.get("livemode") is not False:
                    raise APIError(400,"Only Stripe test-mode webhook events are accepted")
                obj=event.get("data",{}).get("object",{})
                metadata=obj.get("metadata") or {}
                rid=metadata.get("juiced_rental_id")
                payment_intent_id=obj.get("id")
                if event_type not in ("payment_intent.succeeded","payment_intent.payment_failed"):
                    return self.send_json(200,{"received":True,"ignored":True})
                if not all(isinstance(value,str) and value.strip() for value in (event_id,rid,payment_intent_id)):
                    raise APIError(400,"Stripe event is missing required payment or rental references")
                with db() as c:
                    r=c.execute("SELECT * FROM rentals WHERE id=?",(rid,)).fetchone()
                    pi=c.execute("SELECT * FROM stripe_payment_intents WHERE rental_id=? AND provider_ref=?",(rid,payment_intent_id)).fetchone()
                    if not r or not pi:
                        raise APIError(409,"Stripe PaymentIntent is not registered to this JUICED rental")
                    if int(obj.get("amount",-1)) != r["amount_minor"] or str(obj.get("currency","")).lower() != r["currency"].lower():
                        raise APIError(409,"Stripe PaymentIntent amount or currency does not match rental")
                    if event_type == "payment_intent.payment_failed":
                        c.execute("UPDATE stripe_payment_intents SET status='payment_failed',updated_at=? WHERE rental_id=?",(now(),rid))
                        audit(c,"payment_provider","stripe","payment_intent.failed","rental",rid,{"event_ref":event_id,"payment_intent_id":payment_intent_id})
                        c.commit()
                        return self.send_json(200,{"received":True,"rental_status":r["status"],"payment_status":"failed"})
                    received=obj.get("amount_received",-1)
                    if int(received) != r["amount_minor"] or obj.get("status") != "succeeded":
                        raise APIError(409,"Stripe has not confirmed the full rental amount")
                    event_match=c.execute("SELECT * FROM payments WHERE event_ref=?",(event_id,)).fetchone()
                    payment_match=c.execute("SELECT * FROM payments WHERE provider_ref=?",(payment_intent_id,)).fetchone()
                    if event_match or payment_match:
                        if event_match and payment_match and event_match["id"] != payment_match["id"]:
                            raise APIError(409,"Stripe event and PaymentIntent references conflict")
                        existing=event_match or payment_match
                        if existing["rental_id"] != rid or existing["event_ref"] != event_id or existing["provider_ref"] != payment_intent_id or existing["status"] != "succeeded":
                            raise APIError(409,"Stripe event conflicts with an existing payment")
                        return self.send_json(200,{"received":True,"deduplicated":True,"rental_status":r["status"]})
                    if r["status"] != "awaiting_payment":
                        raise APIError(409,"Rental is not awaiting payment")
                    stamp=now()
                    c.execute("INSERT INTO payments VALUES(?,?,?,?,?,?,?,?,?)",(str(uuid.uuid4()),rid,"stripe",payment_intent_id,event_id,"succeeded",r["amount_minor"],r["currency"],stamp))
                    c.execute("UPDATE rentals SET status='paid',paid_at=? WHERE id=?",(stamp,rid))
                    c.execute("UPDATE stripe_payment_intents SET status='succeeded',updated_at=? WHERE rental_id=?",(stamp,rid))
                    audit(c,"payment_provider","stripe","payment.verified","rental",rid,{"event_ref":event_id,"payment_intent_id":payment_intent_id,"mode":"test"})
                    c.commit()
                return self.send_json(200,{"received":True,"deduplicated":False,"rental_status":"paid","hardware_release":"disabled"})
            if path == "/api/v1/payments/webhooks/dev":
                # Hard loopback gate: this simulator must never be reachable from a network client.
                try:
                    if not ipaddress.ip_address(self.client_address[0]).is_loopback:
                        raise APIError(404, "Route not found")
                except ValueError:
                    raise APIError(404, "Route not found")
                raw = json.dumps(data,separators=(",",":"),sort_keys=True).encode()
                sig = self.headers.get("X-JUICED-Signature","")
                expected = hmac.new(WEBHOOK_SECRET.encode(),raw,hashlib.sha256).hexdigest()
                if not hmac.compare_digest(sig,expected): raise APIError(401,"Webhook signature verification failed")
                if data.get("event_type")!="payment.succeeded": raise APIError(400,"Unsupported event type")
                rid = data.get("rental_id")
                pref = data.get("payment_ref")
                eref = data.get("event_ref")

                if not all(isinstance(value, str) and value.strip() for value in (rid, pref, eref)):
                    raise APIError(400, "rental_id, payment_ref, and event_ref are required")

                rid, pref, eref = rid.strip(), pref.strip(), eref.strip()
                with db() as c:
                    r=c.execute("SELECT * FROM rentals WHERE id=?",(rid,)).fetchone()
                    if not r: raise APIError(404,"Rental not found")
                    if int(data.get("amount_minor",-1))!=r["amount_minor"] or data.get("currency")!=r["currency"]: raise APIError(409,"Payment amount or currency does not match rental")
                    event_match=c.execute("SELECT * FROM payments WHERE event_ref=?",(eref,)).fetchone()
                    payment_match=c.execute("SELECT * FROM payments WHERE provider_ref=?",(pref,)).fetchone()
                    if event_match or payment_match:
                        if event_match and payment_match and event_match["id"] != payment_match["id"]:
                            raise APIError(409,"Event and payment references resolve to different payments")
                        existing=event_match or payment_match
                        exact_same_payment = (
                            existing["rental_id"] == rid
                            and existing["provider_ref"] == pref
                            and existing["event_ref"] == eref
                            and existing["amount_minor"] == r["amount_minor"]
                            and existing["currency"] == r["currency"]
                            and existing["status"] == "succeeded"
                        )
                        if not exact_same_payment:
                            raise APIError(409,"Payment reference conflicts with an existing payment")
                        return self.send_json(200,{"accepted":True,"deduplicated":True,"rental_status":r["status"]})
                    if r["status"]!="awaiting_payment": raise APIError(409,"Rental is not awaiting payment")
                    c.execute("INSERT INTO payments VALUES(?,?,?,?,?,?,?,?,?)",(str(uuid.uuid4()),rid,"development",pref,eref,"succeeded",r["amount_minor"],r["currency"],now()))
                    c.execute("UPDATE rentals SET status='paid',paid_at=? WHERE id=?",(now(),rid))
                    audit(c,"payment_provider","development","payment.verified","rental",rid,{"event_ref":eref})
                    c.commit()
                return self.send_json(200,{"accepted":True,"deduplicated":False,"rental_status":"paid","hardware_release":"disabled"})
            if path.endswith("/return") and path.startswith("/api/v1/rentals/"):
                rid=path.split("/")[-2]
                with db() as c:
                    r=c.execute("SELECT * FROM rentals WHERE id=?",(rid,)).fetchone()
                    if not r: raise APIError(404,"Rental not found")
                    if r["status"]!="active": raise APIError(409,"Rental is not active; confirmed dispense is required first")
                    # Active state is intentionally unreachable until hardware adapter is implemented.
                    raise APIError(409,"Hardware return confirmation is not configured")
            raise APIError(404,"Route not found")
        except APIError as e: self.send_json(e.status,{"error":e.message})
        except Exception as e:
            print("ERROR:",repr(e))
            self.send_json(500,{"error":"Internal server error"})

    @staticmethod
    def rental_payload(r):
        return {"rental_id":r["id"],"status":r["status"],"amount_minor":r["amount_minor"],"currency":r["currency"],"machine_id":r["machine_id"],"duration_minutes":r["duration_minutes"],"created_at":r["created_at"]}

def main():
    init_db()
    host, port = os.getenv("JUICED_HOST","127.0.0.1"), int(os.getenv("JUICED_PORT","8080"))
    try:
        loopback_bind = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback_bind = host.lower() == "localhost"
    admin_token = os.getenv("JUICED_ADMIN_TOKEN", "").strip()
    if not loopback_bind and len(admin_token) < 32:
        raise SystemExit("Refusing non-loopback bind: set JUICED_ADMIN_TOKEN to a random secret of at least 32 characters.")
    print(f"JUICED API listening on http://{host}:{port}; hardware_enabled={HARDWARE_ENABLED}; admin_auth={'token' if admin_token else 'loopback-only'}")
    ThreadingHTTPServer((host,port),Handler).serve_forever()

if __name__=="__main__": main()
