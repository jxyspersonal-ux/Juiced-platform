import os, json, hmac, hashlib, secrets, logging, time, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import FastAPI, Depends, Header, HTTPException, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, func, text
from sqlalchemy.exc import IntegrityError
import stripe
from .database import Base, engine, get_db
from .models import Rental, DeviceEvent, StripeEvent, Machine, DeviceCommand, Battery, DeviceCredential, CustomerRentalRequest, StripeFinancialAdjustment, StripeAdjustmentEvent, utcnow
from .security import require_admin, require_station_device
from .vendor_terms import VendorTermsClient
from .vendor_callbacks import parse_vendor_message
from .dispatch import queue_dispense_command, process_device_command
from .pricing import list_rental_plans, RENTAL_PLANS, calculate_net_distribution
from .rate_limit import enforce_public_rental_limit
from .settlement import retrieve_stripe_fee_details

app = FastAPI(title="JUICED API", version="0.2.0")

request_logger = logging.getLogger("juiced.request")

def _route_template(request: Request) -> str:
    """Name the matched route, never the concrete path, which can hold rental or station IDs."""
    return getattr(request.scope.get("route"), "path", None) or "unmatched"

@app.middleware("http")
async def security_headers(request: Request, call_next):
    # Accept only UUID-shaped caller IDs; never reflect arbitrary header text into logs.
    supplied_id = request.headers.get("X-Request-ID", "")
    try:
        request_id = str(uuid.UUID(supplied_id))
    except (ValueError, AttributeError):
        request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.monotonic()
    status_code = 500
    unhandled_exception = False
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception:
        unhandled_exception = True
        # Do not log exception messages, tracebacks, request bodies, query strings,
        # or headers. logger.exception() would append the message and traceback.
        request_logger.error(json.dumps({
            "event": "http_request", "request_id": request_id,
            "method": request.method, "route": _route_template(request),
            "status_code": status_code, "error_class": "unhandled_exception",
        }, separators=(",", ":")))
        raise
    finally:
        if not unhandled_exception:
            record = {
                "event": "http_request", "request_id": request_id,
                "method": request.method, "route": _route_template(request),
                "status_code": status_code,
                "duration_ms": round((time.monotonic() - started) * 1000, 2),
                "error_class": "http_error" if status_code >= 400 else None,
            }
            request_logger.log(
                logging.ERROR if status_code >= 500 else logging.INFO,
                json.dumps(record, separators=(",", ":")),
            )
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'"
    if request.url.path.startswith("/api/") or request.url.path == "/admin/dashboard":
        response.headers["Cache-Control"] = "no-store"
    return response
Base.metadata.create_all(bind=engine)
stripe.api_key = os.getenv("STRIPE_SECRET_KEY") or os.getenv("JUICED_STRIPE_SECRET_KEY", "")
vendor = VendorTermsClient()


class SerialDiagnostics(BaseModel):
    station_did: str = Field(min_length=2, max_length=120)
    diagnostic: dict

class HardwareEventCreate(BaseModel):
    station_did: str = Field(min_length=2, max_length=120)
    event_id: str = Field(min_length=8, max_length=120)
    event_type: str = Field(min_length=3, max_length=40)
    rental_id: str | None = Field(default=None, max_length=80)
    battery_id: str | None = Field(default=None, max_length=120)
    slot_number: int | None = Field(default=None, ge=1, le=1000)
    payload: dict = Field(default_factory=dict)

class HardwareReconciliationCreate(BaseModel):
    station_did: str = Field(min_length=2, max_length=120)
    event_id: str = Field(min_length=8, max_length=120)
    decision: str = Field(pattern="^(confirm_dispense|confirm_no_dispense)$")
    evidence_type: str = Field(pattern="^(manual_inspection)$")
    evidence_reference: str = Field(min_length=3, max_length=160)
    slot_number: int | None = Field(default=None, ge=1, le=1000)
    battery_id: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)

class RentalCreate(BaseModel):
    id: str = Field(min_length=8, max_length=80)
    machine_id: str = Field(min_length=2, max_length=80)
    plan_id: str | None = Field(default=None, min_length=3, max_length=40)
    amount_minor: int | None = Field(default=None, gt=0, le=100000)
    duration_minutes: int | None = Field(default=None, gt=0, le=1440)
    station_did: str | None = None
    slot_number: int | None = Field(default=None, ge=1, le=1000)
    cable_type: int = Field(default=3, ge=1, le=3)

class CustomerRentalCreate(BaseModel):
    model_config = {"extra": "forbid"}
    id: str = Field(min_length=8, max_length=80)
    plan_id: str = Field(min_length=3, max_length=40)
    slot_number: int | None = Field(default=None, ge=1, le=1000)
    cable_type: int = Field(default=3, ge=1, le=3)

class RentalQuoteRequest(BaseModel):
    model_config = {"extra": "forbid"}
    plan_id: str = Field(min_length=3, max_length=40)

class MachineCreate(BaseModel):
    id: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    location_name: str = Field(default="Unassigned", max_length=160)
    station_did: str | None = None

class DeviceCredentialCreate(BaseModel):
    label: str | None = Field(default=None, max_length=120)

def serialize_rental(r):
    return {"id":r.id,"machine_id":r.machine_id,"station_did":r.station_did,"slot_number":r.slot_number,"battery_id":r.battery_id,"cable_type":r.cable_type,
            "amount_minor":r.amount_minor,"currency":r.currency,"duration_minutes":r.duration_minutes,
            "status":r.status,"payment_status":r.payment_status,"payment_intent_id":r.payment_intent_id,
            "device_order_id":r.device_order_id,"dispense_confirmed":r.dispense_confirmed,"dispense_requested_at":r.dispense_requested_at.isoformat() if r.dispense_requested_at else None,
            "activated_at":r.activated_at.isoformat() if r.activated_at else None,
            "expires_at":r.expires_at.isoformat() if r.expires_at else None,
            "returned_at":r.returned_at.isoformat() if r.returned_at else None,
            "created_at":r.created_at.isoformat() if r.created_at else None}

def serialize_admin_rental(r):
    """Owner view. Settlement data must never reach station-authenticated responses."""
    return {**serialize_rental(r),
            "stripe_charge_id":r.stripe_charge_id,"stripe_balance_transaction_id":r.stripe_balance_transaction_id,
            "stripe_fee_currency":r.stripe_fee_currency,"stripe_fee_minor":r.stripe_fee_minor,
            "net_after_stripe_minor":r.net_after_stripe_minor,
            "location_commission_minor":r.location_commission_minor,"juiced_net_minor":r.juiced_net_minor,
            "fee_reconciliation_status":r.fee_reconciliation_status,
            "fee_reconciled_at":r.fee_reconciled_at.isoformat() if r.fee_reconciled_at else None}

def reconcile_rental(r):
    # Payment provider confirmation and correlated physical dispense are both required.
    if r.payment_status == "succeeded" and r.dispense_confirmed and r.status not in {"active","returned","expired"}:
        now=utcnow()
        r.status="active"; r.activated_at=now
        r.expires_at=now+timedelta(minutes=r.duration_minutes)
    elif r.payment_status == "succeeded" and not r.dispense_confirmed:
        r.status="paid_waiting_for_dispense"
    elif r.dispense_confirmed and r.payment_status != "succeeded":
        r.status="dispensed_waiting_for_payment"
    return r


def payment_intent_matches_rental(intent, rental: Rental, station_did: str) -> bool:
    """Validate all server-owned correlation fields before reusing a stored intent."""
    metadata = getattr(intent, "metadata", None) or {}
    return (
        getattr(intent, "amount", None) == rental.amount_minor
        and str(getattr(intent, "currency", "")).lower() == rental.currency.lower()
        and metadata.get("rental_id") == rental.id
        and metadata.get("machine_id") == rental.machine_id
        and bool(rental.station_did)
        and rental.station_did == station_did
        and metadata.get("station_did") == station_did
    )


@app.get("/api/v1/rental-plans")
def get_rental_plans():
    """Public customer-facing catalog; only plans with approved fixed terms are exposed."""
    return {"plans": list_rental_plans(), "currency": "usd"}


@app.get("/health")
def health():
    return {"ok":True,"service":"juiced-api","version":"0.2.0","vendor":vendor.readiness()}

@app.get("/ready")
def readiness():
    """Read-only dependency readiness check; never initializes or migrates the database."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        # Keep infrastructure details out of the public health response.
        raise HTTPException(status_code=503, detail="Service not ready")
    return {"ready": True, "service": "juiced-api"}

@app.get("/api/v1/device/identity")
def device_identity(device: Machine = Depends(require_station_device)):
    if device is None:
        raise HTTPException(409, "A station-specific credential is required; legacy shared tokens cannot verify station identity")
    return {"machine_id": device.id, "station_did": device.station_did}

@app.post("/api/v1/admin/machines", dependencies=[Depends(require_admin)])
def create_machine(body: MachineCreate, db: Session=Depends(get_db)):
    if db.get(Machine,body.id): raise HTTPException(409,"Machine already exists")
    row=Machine(**body.model_dump()); db.add(row); db.commit()
    return {"id":row.id,"name":row.name,"location_name":row.location_name,"station_did":row.station_did,"status":row.status}


@app.post("/api/v1/admin/machines/{machine_id}/device-credentials", dependencies=[Depends(require_admin)])
def provision_device_credential(machine_id: str, body: DeviceCredentialCreate, db: Session=Depends(get_db)):
    machine = db.get(Machine, machine_id)
    if not machine or not machine.station_did:
        raise HTTPException(404, "Registered machine with a station DID not found")
    # Rotation is atomic: all prior credentials for this machine are revoked
    # before the replacement token is committed and returned once.
    now = utcnow()
    active = db.scalars(select(DeviceCredential).where(
        DeviceCredential.machine_id == machine_id,
        DeviceCredential.revoked_at.is_(None)
    )).all()
    for old in active:
        old.revoked_at = now
    raw_token = secrets.token_urlsafe(48)
    credential = DeviceCredential(
        id=secrets.token_hex(16),
        machine_id=machine_id,
        token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        label=body.label,
        created_by="admin",
        created_at=now,
    )
    db.add(credential)
    db.commit()
    return {"credential_id": credential.id, "machine_id": machine.id,
            "station_did": machine.station_did, "token": raw_token,
            "created_at": now.isoformat(), "warning": "Store this token securely; it will not be shown again."}

@app.post("/api/v1/admin/device-credentials/{credential_id}/revoke", dependencies=[Depends(require_admin)])
def revoke_device_credential(credential_id: str, db: Session=Depends(get_db)):
    credential = db.get(DeviceCredential, credential_id)
    if not credential:
        raise HTTPException(404, "Device credential not found")
    if credential.revoked_at is None:
        credential.revoked_at = utcnow()
        db.commit()
    return {"credential_id": credential.id, "revoked": True,
            "revoked_at": credential.revoked_at.isoformat()}

@app.post("/api/v1/rentals/quote")
def create_rental_quote(
    body: RentalQuoteRequest,
    request: Request,
    device: Machine = Depends(require_station_device),
    db: Session = Depends(get_db),
):
    if device is None or not device.station_did:
        raise HTTPException(401, "A station-specific credential is required")
    enforce_public_rental_limit(request, db, endpoint="quote", machine_id=device.id)
    plan = next((item for item in RENTAL_PLANS if item.plan_id == body.plan_id), None)
    if plan is None:
        raise HTTPException(422, "Unknown rental plan")
    return {"machine_id": device.id, "station_did": device.station_did,
            "plan_id": plan.plan_id, "amount_minor": plan.amount_minor,
            "duration_minutes": plan.duration_minutes, "currency": "usd"}


@app.post("/api/v1/device/rentals")
def create_customer_rental(
    body: CustomerRentalCreate,
    request: Request,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=120),
    device: Machine = Depends(require_station_device),
    db: Session = Depends(get_db),
):
    if device is None or not device.station_did:
        raise HTTPException(401, "A station-specific device credential is required")
    plan = next((item for item in RENTAL_PLANS if item.plan_id == body.plan_id), None)
    if plan is None:
        raise HTTPException(422, "Unknown rental plan")

    # Fingerprint only the semantic checkout options. A retry may arrive with a
    # newly generated rental ID after a lost response; it must still resolve to
    # the original rental when the same key and options are supplied.
    canonical = json.dumps({
        "machine_id": device.id,
        "station_did": device.station_did,
        "plan_id": body.plan_id,
        "slot_number": body.slot_number,
        "cable_type": body.cable_type,
    }, sort_keys=True, separators=(",", ":"))
    fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    existing_request = db.query(CustomerRentalRequest).filter_by(
        station_did=device.station_did, idempotency_key=idempotency_key
    ).first()
    if existing_request:
        if not hmac.compare_digest(existing_request.request_fingerprint, fingerprint):
            raise HTTPException(409, "Idempotency key was already used for a different rental request")
        existing_rental = db.get(Rental, existing_request.rental_id)
        if existing_rental is None:
            raise HTTPException(503, "The original rental record is unavailable; do not create a new checkout")
        return serialize_rental(existing_rental)

    if db.get(Rental, body.id):
        raise HTTPException(409, "Rental ID already exists")
    enforce_public_rental_limit(request, db, endpoint="rental", machine_id=device.id)
    row = Rental(id=body.id, machine_id=device.id, station_did=device.station_did,
        slot_number=body.slot_number, cable_type=body.cable_type,
        amount_minor=plan.amount_minor, duration_minutes=plan.duration_minutes,
        device_order_id=str(int(secrets.token_hex(5), 16)))
    request_record = CustomerRentalRequest(
        station_did=device.station_did,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
        rental_id=body.id,
    )
    db.add(row)
    db.add(request_record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raced_request = db.query(CustomerRentalRequest).filter_by(
            station_did=device.station_did, idempotency_key=idempotency_key
        ).first()
        if raced_request is None:
            raise HTTPException(409, "Rental request conflicted with an existing record; retry with the same idempotency key")
        if not hmac.compare_digest(raced_request.request_fingerprint, fingerprint):
            raise HTTPException(409, "Idempotency key was already used for a different rental request")
        raced_rental = db.get(Rental, raced_request.rental_id)
        if raced_rental is None:
            raise HTTPException(503, "The original rental record is unavailable; do not create a new checkout")
        return serialize_rental(raced_rental)
    db.refresh(row)
    return serialize_rental(row)


@app.post("/api/v1/admin/rentals", dependencies=[Depends(require_admin)])
def create_rental(body: RentalCreate, db: Session=Depends(get_db)):
    if db.get(Rental,body.id): raise HTTPException(409,"Rental already exists")
    machine=db.get(Machine,body.machine_id)
    if not machine: raise HTTPException(404,"Machine not found")
    data=body.model_dump()
    if data.get("plan_id"):
        plan = next((item for item in RENTAL_PLANS if item.plan_id == data["plan_id"]), None)
        if plan is None: raise HTTPException(422, "Unknown rental plan")
        if data.get("amount_minor") not in (None, plan.amount_minor) or data.get("duration_minutes") not in (None, plan.duration_minutes):
            raise HTTPException(422, "Rental amount and duration must match the selected server-side plan")
        data["amount_minor"] = plan.amount_minor
        data["duration_minutes"] = plan.duration_minutes
    elif data.get("amount_minor") is None or data.get("duration_minutes") is None:
        raise HTTPException(422, "A valid plan_id or both amount_minor and duration_minutes are required")
    data.pop("plan_id", None)
    if data.get("station_did") and machine.station_did and data["station_did"] != machine.station_did:
        raise HTTPException(409,"Rental station DID does not match machine mapping")
    data["station_did"]=data.get("station_did") or machine.station_did
    row=Rental(**data,device_order_id=str(int(secrets.token_hex(5),16)))
    db.add(row); db.commit(); db.refresh(row)
    return serialize_rental(row)

@app.get("/api/v1/admin/rentals/{rental_id}/adjustments", dependencies=[Depends(require_admin)])
def admin_rental_adjustments(rental_id: str, db: Session=Depends(get_db)):
    if db.get(Rental, rental_id) is None:
        raise HTTPException(404, "Rental not found")
    rows=db.scalars(select(StripeFinancialAdjustment).where(
        StripeFinancialAdjustment.rental_id==rental_id).order_by(
        StripeFinancialAdjustment.created_at)).all()
    return {"rental_id":rental_id,"adjustments":[serialize_adjustment(a) for a in rows]}

@app.get("/api/v1/admin/rentals", dependencies=[Depends(require_admin)])
def list_rentals(limit: int=100, db: Session=Depends(get_db)):
    rows=db.scalars(select(Rental).order_by(Rental.created_at.desc()).limit(min(max(limit,1),500))).all()
    return [serialize_admin_rental(r) for r in rows]

@app.get("/api/v1/admin/batteries", dependencies=[Depends(require_admin)])
def list_batteries(db: Session=Depends(get_db)):
    rows=db.scalars(select(Battery).order_by(Battery.last_seen_at.desc()).limit(500)).all()
    return [{"id":b.id,"station_did":b.station_did,"machine_id":b.machine_id,
             "slot_number":b.slot_number,"status":b.status,"last_rental_id":b.last_rental_id,
             "last_seen_at":b.last_seen_at.isoformat() if b.last_seen_at else None}
            for b in rows]


@app.get("/api/v1/admin/machines", dependencies=[Depends(require_admin)])
def list_machines(db: Session=Depends(get_db)):
    rows=db.scalars(select(Machine).order_by(Machine.name)).all()
    timeout_seconds=max(15, int(os.getenv("JUICED_HEARTBEAT_TIMEOUT_SECONDS", "90")))
    now=utcnow()
    result=[]
    for machine in rows:
        last=machine.last_heartbeat_at
        if last is not None and last.tzinfo is None:
            # SQLite may return naive UTC datetimes while PostgreSQL returns aware values.
            last=last.replace(tzinfo=timezone.utc)
        age=(now-last).total_seconds() if last is not None else None
        status=("online" if age is not None and age <= timeout_seconds else "offline") if machine.station_did else "unconfigured"
        result.append({"id":machine.id,"name":machine.name,"location_name":machine.location_name,
            "station_did":machine.station_did,"status":status,
            "last_heartbeat_at":machine.last_heartbeat_at.isoformat() if machine.last_heartbeat_at else None,
            "heartbeat_age_seconds":max(0, int(age)) if age is not None else None})
    return result

@app.get("/api/v1/rentals/{rental_id}")
def get_rental_status(rental_id: str, device: Machine=Depends(require_station_device), db: Session=Depends(get_db)):
    rental=db.get(Rental,rental_id)
    if not rental or (device and rental.machine_id != device.id): raise HTTPException(404,"Rental not found")
    return serialize_rental(rental)


@app.post("/api/v1/device/hardware/serial-diagnostics")
def upload_serial_diagnostics(body: SerialDiagnostics, device: Machine=Depends(require_station_device), db: Session=Depends(get_db)):
    # Metadata-only report. This endpoint never dispatches a serial command.
    if device and body.station_did != device.station_did:
        raise HTTPException(403, "Station identity does not match device credential")
    if body.diagnostic.get("probeMode") != "metadata_only_no_open_no_write":
        raise HTTPException(400, "Only non-invasive serial diagnostics are accepted")
    if len(json.dumps(body.diagnostic, separators=(",", ":")).encode("utf-8")) > 16_384:
        raise HTTPException(413, "Serial diagnostic report exceeds 16 KB")
    allowed_paths = {
        "/dev/ttyS7", "/dev/ttyS1", "/dev/ttyHS2", "/dev/ttyBBposUart",
        "/dev/ttyHSL0", "/dev/ttyMT0", "/dev/ttyMT1", "/dev/ttyMT2",
        "/dev/ttyMT3", "/dev/ttyST0"
    }
    candidates = body.diagnostic.get("candidates", [])
    if not isinstance(candidates, list) or any(
        not isinstance(item, dict) or item.get("path") not in allowed_paths
        for item in candidates
    ):
        raise HTTPException(400, "Unexpected serial diagnostic path")
    canonical=json.dumps({"station_did":body.station_did,"diagnostic":body.diagnostic},sort_keys=True,separators=(",",":"))
    event_key=hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    existing=db.scalar(select(DeviceEvent).where(DeviceEvent.event_key==event_key))
    if existing:
        return {"received":True,"duplicate":True,"event_type":"serial_path_diagnostic"}
    db.add(DeviceEvent(event_key=event_key,station_did=body.station_did,event_type="serial_path_diagnostic",payload=body.diagnostic))
    db.commit()
    return {"received":True,"duplicate":False,"event_type":"serial_path_diagnostic","hardware_commands_sent":False}


@app.get("/api/v1/admin/hardware/serial-diagnostics", dependencies=[Depends(require_admin)])
def list_serial_diagnostics(limit: int=20, db: Session=Depends(get_db)):
    rows=db.scalars(
        select(DeviceEvent).where(DeviceEvent.event_type=="serial_path_diagnostic")
        .order_by(DeviceEvent.received_at.desc()).limit(min(max(limit,1),100))
    ).all()
    return [{"station_did":row.station_did,"diagnostic":row.payload,
             "received_at":row.received_at.isoformat() if row.received_at else None}
            for row in rows]



@app.get("/api/v1/device/hardware/commands")
def poll_local_hardware_commands(station_did: str, device: Machine=Depends(require_station_device), db: Session=Depends(get_db)):
    if os.getenv("JUICED_HARDWARE_RELEASE_ENABLED", "false").lower() != "true":
        raise HTTPException(503, "JUICED master hardware-release safety gate is locked")
    if os.getenv("JUICED_LOCAL_HARDWARE_ENABLED", "false").lower() != "true":
        raise HTTPException(503, "JUICED local hardware queue is disabled")
    if device and station_did != device.station_did:
        raise HTTPException(403, "Station identity does not match device credential")
    if device:
        station_did = device.station_did
    machine=db.scalar(select(Machine).where(Machine.station_did==station_did))
    if not machine:
        raise HTTPException(404, "Station is not registered")
    # Polling is deliberately non-consuming. The same stable command ID is
    # returned until a terminal hardware event is recorded. A lost HTTP response
    # therefore cannot lose the command or create a second command.
    rows=db.scalars(
        select(DeviceCommand)
        .where(DeviceCommand.station_did==station_did, DeviceCommand.status.in_({"awaiting_station","delivered"}))
        .order_by(DeviceCommand.created_at)
        .limit(10)
    ).all()
    commands=[
        {"command_id":row.id,"rental_id":row.rental_id,"operation":row.operation,"params":row.params}
        for row in rows
    ]
    return {"commands":commands}


@app.post("/api/v1/device/hardware/commands/{command_id}/ack")
def acknowledge_local_hardware_command(command_id: str, station_did: str, device: Machine=Depends(require_station_device), db: Session=Depends(get_db)):
    if os.getenv("JUICED_HARDWARE_RELEASE_ENABLED", "false").lower() != "true":
        raise HTTPException(503, "JUICED master hardware-release safety gate is locked")
    if os.getenv("JUICED_LOCAL_HARDWARE_ENABLED", "false").lower() != "true":
        raise HTTPException(503, "JUICED local hardware queue is disabled")
    if device and station_did != device.station_did:
        raise HTTPException(403, "Station identity does not match device credential")
    if device:
        station_did = device.station_did
    machine=db.scalar(select(Machine).where(Machine.station_did==station_did))
    if not machine:
        raise HTTPException(404, "Station is not registered")
    command=db.get(DeviceCommand,command_id)
    if not command or command.station_did != station_did or command.machine_id != machine.id:
        raise HTTPException(404, "Command does not belong to this station")
    if command.status == "completed":
        return {"acknowledged":True,"duplicate":True,"status":"completed"}
    if command.status == "delivered":
        return {"acknowledged":True,"duplicate":True,"status":"delivered"}
    if command.status != "awaiting_station":
        raise HTTPException(409, "Command is not awaiting station acknowledgement")
    rental=db.get(Rental,command.rental_id)
    if not rental or rental.payment_status != "succeeded" or rental.dispense_confirmed:
        raise HTTPException(409, "Rental is no longer eligible for station execution")
    # The station must durably persist command_id in its own dedupe journal
    # BEFORE calling this endpoint and BEFORE actuating the release mechanism.
    command.status="delivered"
    command.result_message="Station acknowledged durable receipt; physical outcome remains unconfirmed."
    command.attempts += 1
    db.commit()
    return {"acknowledged":True,"duplicate":False,"status":command.status,
            "physical_dispense_confirmed":False}


@app.post("/api/v1/device/hardware/events")
def ingest_local_hardware_event(body: HardwareEventCreate, device: Machine=Depends(require_station_device), db: Session=Depends(get_db)):
    allowed={"dispense_confirmed","battery_returned","dispense_failed","heartbeat"}
    if device and body.station_did != device.station_did:
        raise HTTPException(403, "Station identity does not match device credential")
    if body.event_type not in allowed:
        raise HTTPException(400, "Unsupported hardware event type")
    if len(json.dumps(body.model_dump(), separators=(",", ":")).encode("utf-8")) > 16_384:
        raise HTTPException(413, "Hardware event exceeds 16 KB")
    machine=db.scalar(select(Machine).where(Machine.station_did==body.station_did))
    if not machine:
        raise HTTPException(404, "Station is not registered")
    event_key=hashlib.sha256((body.station_did + ":" + body.event_id).encode("utf-8")).hexdigest()
    if db.scalar(select(DeviceEvent).where(DeviceEvent.event_key==event_key)):
        return {"received":True,"duplicate":True,"event_type":body.event_type}
    rental=None
    command=None
    if body.event_type == "heartbeat":
        machine.last_heartbeat_at=utcnow()
        machine.status="online"
    else:
        if not body.rental_id:
            raise HTTPException(400, "Rental ID is required for this hardware event")
        rental=db.get(Rental,body.rental_id)
        if not rental or rental.station_did != body.station_did or rental.machine_id != machine.id:
            raise HTTPException(404, "Rental does not belong to this station")
        command=db.scalar(select(DeviceCommand).where(DeviceCommand.rental_id==rental.id))
        if body.event_type == "dispense_confirmed":
            if rental.payment_status != "succeeded" or not rental.dispense_requested_at:
                raise HTTPException(409, "A confirmed Stripe payment and recorded dispense request are required")
            if not command or command.status not in {"delivered","awaiting_station"}:
                raise HTTPException(409, "No matching local station command is awaiting confirmation")
            if body.slot_number is None:
                raise HTTPException(400, "Verified slot number is required")
            rental.dispense_confirmed=True
            rental.slot_number=body.slot_number
            rental.battery_id=body.battery_id or rental.battery_id
            if rental.battery_id:
                battery=db.get(Battery,rental.battery_id)
                if not battery:
                    battery=Battery(id=rental.battery_id,station_did=body.station_did,machine_id=machine.id)
                    db.add(battery)
                battery.station_did=body.station_did
                battery.machine_id=machine.id
                battery.slot_number=body.slot_number
                battery.status="rented"
                battery.last_rental_id=rental.id
                battery.last_seen_at=utcnow()
            command.status="completed"
            command.result_message="Local station reported physical dispense confirmation."
            reconcile_rental(rental)
        elif body.event_type == "battery_returned":
            if rental.status not in {"active","expired","expired_pending_cutoff"}:
                raise HTTPException(409, "Rental is not eligible for a battery return")
            if not body.battery_id or (rental.battery_id and body.battery_id != rental.battery_id):
                raise HTTPException(409, "Returned battery ID does not match the rental")
            rental.status="returned"
            rental.returned_at=utcnow()
            battery=db.get(Battery,body.battery_id)
            if battery:
                battery.status="available"
                battery.slot_number=body.slot_number or battery.slot_number
                battery.last_seen_at=utcnow()
        elif body.event_type == "dispense_failed":
            if rental.payment_status != "succeeded" or not rental.dispense_requested_at:
                raise HTTPException(409, "A confirmed payment and recorded dispense request are required")
            if not command or command.status not in {"delivered","awaiting_station","uncertain"}:
                raise HTTPException(409, "No matching local station command is awaiting a failure report")
            if rental.dispense_confirmed:
                raise HTTPException(409, "A confirmed dispense cannot be changed to failed")
            rental.status="dispense_exception"
            command.status="uncertain"
            command.result_message="Local station reported a dispense failure; reconcile before retrying."
    stored_payload={**body.payload,"event_id":body.event_id,"event_type":body.event_type}
    if body.battery_id:
        stored_payload["battery_id"]=body.battery_id
    if body.slot_number is not None:
        stored_payload["slot_number"]=body.slot_number
    db.add(DeviceEvent(
        event_key=event_key,station_did=body.station_did,
        rental_id=rental.id if rental else None,event_type="hardware_"+body.event_type,
        payload=stored_payload
    ))
    db.commit()
    return {"received":True,"duplicate":False,"event_type":body.event_type,
            "rental":serialize_rental(rental) if rental else None}

@app.get("/api/v1/admin/inventory", dependencies=[Depends(require_admin)])
def list_admin_inventory(
    station_did: str | None = None,
    machine_id: str | None = None,
    status: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
):
    """Read-only inventory register. Recorded status is not proof of physical presence."""
    query = select(Battery)
    if station_did:
        query = query.where(Battery.station_did == station_did)
    if machine_id:
        query = query.where(Battery.machine_id == machine_id)
    if status:
        query = query.where(Battery.status == status)
    rows = db.scalars(
        query.order_by(Battery.station_did, Battery.machine_id, Battery.slot_number, Battery.id)
        .limit(min(max(limit, 1), 500))
    ).all()
    items = [{
        "battery_id": battery.id,
        "station_did": battery.station_did,
        "machine_id": battery.machine_id,
        "slot_number": battery.slot_number,
        "recorded_status": battery.status,
        "last_rental_id": battery.last_rental_id,
        "last_seen_at": battery.last_seen_at.isoformat() if battery.last_seen_at else None,
        "physical_presence_confirmed": False,
    } for battery in rows]
    counts = {}
    for item in items:
        counts[item["recorded_status"]] = counts.get(item["recorded_status"], 0) + 1
    return {"items": items, "returned": len(items), "counts_in_result": counts,
            "limit": min(max(limit, 1), 500), "physical_presence_confirmed": False}


@app.get("/api/v1/admin/hardware/reconciliation-queue", dependencies=[Depends(require_admin)])
def list_hardware_reconciliation_queue(limit: int=100, db: Session=Depends(get_db)):
    rows=db.scalars(
        select(DeviceCommand)
        .where(DeviceCommand.status.in_({"uncertain","delivered","awaiting_station"}))
        .order_by(DeviceCommand.updated_at.desc())
        .limit(min(max(limit,1),500))
    ).all()
    result=[]
    for command in rows:
        rental=db.get(Rental, command.rental_id)
        result.append({
            "command_id":command.id,"station_did":command.station_did,
            "machine_id":command.machine_id,"operation":command.operation,
            "status":command.status,"attempts":command.attempts,
            "created_at":command.created_at.isoformat() if command.created_at else None,
            "updated_at":command.updated_at.isoformat() if command.updated_at else None,
            "result_message":command.result_message,
            "rental":serialize_rental(rental) if rental else None,
            "automatic_retry":False
        })
    return {"items":result,"automatic_retry":False}


@app.post("/api/v1/admin/hardware/commands/{command_id}/reconcile", dependencies=[Depends(require_admin)])
def reconcile_uncertain_hardware_command(command_id: str, body: HardwareReconciliationCreate, db: Session=Depends(get_db)):
    """
    Operator-reviewed resolution for a command whose physical outcome is uncertain.
    This records evidence and reconciles state; it NEVER sends or retries a hardware command.
    """
    machine=db.scalar(select(Machine).where(Machine.station_did==body.station_did))
    if not machine:
        raise HTTPException(404, "Station is not registered")
    command=db.get(DeviceCommand, command_id)
    if not command or command.station_did != body.station_did or command.machine_id != machine.id:
        raise HTTPException(404, "Command does not belong to this station")
    rental=db.get(Rental, command.rental_id)
    if not rental or rental.station_did != body.station_did or rental.machine_id != machine.id:
        raise HTTPException(409, "Command rental and station mapping are inconsistent")
    event_key=hashlib.sha256((body.station_did + ":reconcile:" + body.event_id).encode("utf-8")).hexdigest()
    audit_payload={
        "command_id":command.id,"rental_id":rental.id,"decision":body.decision,
        "evidence_type":body.evidence_type,"evidence_reference":body.evidence_reference,
        "slot_number":body.slot_number,"battery_id":body.battery_id,"notes":body.notes,
        "automatic_retry":False
    }
    existing=db.scalar(select(DeviceEvent).where(DeviceEvent.event_key==event_key))
    if existing:
        if existing.payload != audit_payload:
            raise HTTPException(409, "Reconciliation event ID was reused with different evidence")
        return {"reconciled":True,"duplicate":True,"decision":body.decision,"command_status":command.status,
                "hardware_commands_sent":False}
    if command.status not in {"uncertain", "delivered", "awaiting_station"}:
        raise HTTPException(409, "Only an unresolved station command can be reconciled")
    if rental.dispense_confirmed or command.status == "completed":
        raise HTTPException(409, "Physical dispense is already confirmed")
    if rental.payment_status != "succeeded" or not rental.dispense_requested_at:
        raise HTTPException(409, "A successful payment and recorded dispense request are required")
    if body.decision == "confirm_dispense":
        if body.slot_number is None:
            raise HTTPException(400, "A verified physical slot number is required to confirm dispense")
        if body.battery_id:
            battery=db.get(Battery, body.battery_id)
            if battery and (battery.station_did != body.station_did or battery.machine_id != machine.id):
                raise HTTPException(409, "Battery is registered to a different station")
            if not battery:
                battery=Battery(id=body.battery_id,station_did=body.station_did,machine_id=machine.id)
                db.add(battery)
            battery.slot_number=body.slot_number
            battery.status="rented"
            battery.last_rental_id=rental.id
            battery.last_seen_at=utcnow()
            rental.battery_id=body.battery_id
        rental.slot_number=body.slot_number
        rental.dispense_confirmed=True
        command.status="completed"
        command.result_message="Operator reconciled physical dispense using recorded manual inspection evidence."
        reconcile_rental(rental)
    else:
        command.status="reconciled_no_dispense"
        command.result_message="Operator confirmed no physical dispense; automatic replay remains prohibited."
        rental.status="dispense_exception"
    db.add(DeviceEvent(
        event_key=event_key,station_did=body.station_did,rental_id=rental.id,
        event_type="hardware_command_reconciliation",payload=audit_payload
    ))
    db.commit()
    return {"reconciled":True,"duplicate":False,"decision":body.decision,
            "command_status":command.status,"rental":serialize_rental(rental),
            "hardware_commands_sent":False}

@app.post("/api/v1/terminal/connection-token")
def terminal_connection_token(device: Machine=Depends(require_station_device)):
    if not stripe.api_key or not stripe.api_key.startswith("sk_test_"): raise HTTPException(503,"JUICED sandbox requires a Stripe test secret key (sk_test_...). Live keys are blocked.")
    location=os.getenv("STRIPE_TERMINAL_LOCATION_ID") or os.getenv("JUICED_STRIPE_TERMINAL_LOCATION_ID")
    if not location: raise HTTPException(503,"Stripe Terminal Location is not configured")
    try:
        token=stripe.terminal.ConnectionToken.create(location=location)
        return {"secret":token.secret}
    except Exception as exc:
        raise HTTPException(502,"Stripe Terminal connection token could not be created") from exc

@app.post("/api/v1/rentals/{rental_id}/payment-intent")
def create_payment_intent(rental_id: str, device: Machine=Depends(require_station_device), db: Session=Depends(get_db)):
    if not stripe.api_key or not stripe.api_key.startswith("sk_test_"): raise HTTPException(503,"JUICED sandbox requires a Stripe test secret key (sk_test_...). Live keys are blocked.")
    rental=db.get(Rental,rental_id)
    # A PaymentIntent is scoped to the authenticated station, not merely a
    # caller-supplied rental ID or a matching machine identifier.
    if (not rental or rental.machine_id != device.id
            or not device.station_did or rental.station_did != device.station_did):
        raise HTTPException(404,"Rental not found")
    if rental.payment_intent_id:
        try:
            pi=stripe.PaymentIntent.retrieve(rental.payment_intent_id)
            if not payment_intent_matches_rental(pi, rental, device.station_did):
                raise HTTPException(409, "Existing Stripe PaymentIntent does not match this rental")
            if pi.status in {"requires_payment_method","requires_confirmation","requires_action","processing"}:
                return {"client_secret":pi.client_secret,"amount_minor":rental.amount_minor,"currency":rental.currency,"payment_intent_id":pi.id}
            if pi.status=="succeeded":
                rental.payment_status="succeeded"; reconcile_rental(rental); db.commit()
                raise HTTPException(409,"Payment already succeeded; reconcile the existing rental")
            # A terminal or unfamiliar existing intent must never fall through to
            # PaymentIntent.create with the same idempotency key. Stripe can replay
            # the original canceled intent instead of creating a retryable payment.
            raise HTTPException(409,"Existing payment is not reusable; create a new rental to retry")
        except stripe.error.StripeError as exc:
            raise HTTPException(502,"Could not retrieve existing payment") from exc
    if rental.status not in {"awaiting_payment","paid_waiting_for_dispense"}:
        raise HTTPException(409,"Rental is not eligible for a new payment")
    try:
        pi=stripe.PaymentIntent.create(amount=rental.amount_minor,currency=rental.currency,
            payment_method_types=["card_present"],capture_method="automatic",
            metadata={"rental_id":rental.id,"machine_id":rental.machine_id,
                      "station_did":device.station_did},
            idempotency_key="juiced-rental-"+rental.id)
    except Exception as exc:
        raise HTTPException(502,"Stripe PaymentIntent creation failed") from exc
    rental.payment_intent_id=pi.id; db.commit()
    return {"client_secret":pi.client_secret,"amount_minor":rental.amount_minor,"currency":rental.currency,"payment_intent_id":pi.id}

def serialize_adjustment(a):
    return {"id":a.id,"rental_id":a.rental_id,"payment_intent_id":a.payment_intent_id,
        "charge_id":a.charge_id,"source_type":a.source_type,"source_object_id":a.source_object_id,
        "currency":a.currency,"gross_amount_minor":a.gross_amount_minor,
        "fee_amount_minor":a.fee_amount_minor,"net_amount_minor":a.net_amount_minor,
        "venue_share_delta_minor":a.venue_share_delta_minor,"juiced_share_delta_minor":a.juiced_share_delta_minor,
        "financial_state":a.financial_state,"processing_status":a.processing_status,
        "fees_settled":a.fee_amount_minor is not None,
        "source_created_at":a.source_created_at.isoformat() if a.source_created_at else None,
        "created_at":a.created_at.isoformat() if a.created_at else None}


def _parse_stripe_timestamp(value):
    try:
        if value in (None, ""):
            return None
        return datetime.fromtimestamp(int(value), tz=timezone.utc)
    except (ValueError, TypeError, OSError, OverflowError):
        return None


# A dispute's lifecycle state. The closed state (won/lost) is resolved from the
# dispute status at close time, not from this map.
_DISPUTE_OPEN_STATES = {
    "charge.dispute.created": "disputed",
    "charge.dispute.funds_withdrawn": "disputed",
    "charge.dispute.funds_reinstated": "dispute_funds_reinstated",
}


def _record_stripe_adjustment(db, *, rental, payment_intent_id, charge_id, source_type,
                              source_object_id, signed_amount_minor, currency,
                              financial_state, source_created_at):
    """Record one immutable, idempotent refund/dispute/reversal fact.

    Amounts are signed minor units (negative = funds leaving JUICED). Fee and net
    are left NULL until authoritative Stripe BalanceTransaction data is retrieved;
    NULL must never be read as zero. A repeated source object is not re-inserted;
    only a dispute's lifecycle state may advance. Returns (adjustment_or_None, status).
    """
    if not source_object_id:
        return None, "missing_source_object"
    existing = db.scalar(select(StripeFinancialAdjustment).where(
        StripeFinancialAdjustment.source_type == source_type,
        StripeFinancialAdjustment.source_object_id == source_object_id))
    if existing is not None:
        if source_type == "dispute" and financial_state and existing.financial_state != financial_state:
            existing.financial_state = financial_state
        return existing, "duplicate_object"
    if rental is None:
        return None, "unmatched_payment_intent"
    adjustment = StripeFinancialAdjustment(
        id="adj_" + secrets.token_hex(10),
        rental_id=rental.id, payment_intent_id=payment_intent_id or "",
        charge_id=charge_id or "", source_type=source_type, source_object_id=source_object_id,
        currency=(currency or rental.currency or "usd").lower(),
        gross_amount_minor=signed_amount_minor,
        fee_amount_minor=None, net_amount_minor=None,
        venue_share_delta_minor=None, juiced_share_delta_minor=None,
        financial_state=financial_state or "recorded", processing_status="recorded",
        source_created_at=source_created_at)
    db.add(adjustment)
    return adjustment, "recorded"


@app.post("/api/v1/payments/webhooks/stripe")
@app.post("/api/v1/stripe/webhook")
async def stripe_webhook(request: Request, background_tasks: BackgroundTasks, db: Session=Depends(get_db), stripe_signature: str | None=Header(default=None)):
    secret=os.getenv("STRIPE_WEBHOOK_SECRET") or os.getenv("JUICED_STRIPE_WEBHOOK_SECRET")
    if not secret: raise HTTPException(503,"Stripe webhook signing secret is not configured")
    try: event=stripe.Webhook.construct_event(await request.body(),stripe_signature,secret)
    except Exception: raise HTTPException(400,"Invalid Stripe webhook signature")
    # This endpoint is a staging-only integration: reject live-mode events even
    # if they carry a valid signature from a misconfigured webhook secret.
    if getattr(event, "livemode", None) is not False:
        raise HTTPException(400, "Live-mode Stripe events are not accepted by JUICED staging")
    if db.get(StripeEvent,event.id): return {"received":True,"duplicate":True}
    command=None
    dispatch_message=None
    if event.type in {"payment_intent.succeeded","payment_intent.payment_failed","payment_intent.canceled"}:
        obj=event.data.object
        metadata=obj.metadata or {}
        rental_id=metadata.get("rental_id")
        rental=db.get(Rental,rental_id) if rental_id else None
        # Never mutate payment state or queue a device command unless every
        # server-stored payment attribute matches the signed Stripe object.
        if not rental or rental.payment_intent_id != obj.id:
            raise HTTPException(400, "Stripe PaymentIntent does not match a JUICED rental")
        if (getattr(obj, "amount", None) != rental.amount_minor
                or str(getattr(obj, "currency", "")).lower() != rental.currency.lower()
                or metadata.get("machine_id") != rental.machine_id
                or not rental.station_did
                or metadata.get("station_did") != rental.station_did):
            raise HTTPException(400, "Stripe PaymentIntent amount, currency, or machine metadata does not match the rental")
        incoming_status="succeeded" if event.type=="payment_intent.succeeded" else "failed"
        # Stripe can deliver distinct events out of order. Once funds are
        # confirmed, a late failure/cancellation event must not downgrade
        # the rental or make a paid rental appear unpaid.
        if rental.payment_status != "succeeded" or incoming_status == "succeeded":
            rental.payment_status=incoming_status
        reconcile_rental(rental)
        if event.type=="payment_intent.succeeded":
            command,dispatch_message=queue_dispense_command(rental,db)
    elif event.type=="charge.refunded":
        charge=event.data.object
        payment_intent_id=str(getattr(charge,"payment_intent","") or "")
        rental=db.scalar(select(Rental).where(Rental.payment_intent_id==payment_intent_id)) if payment_intent_id else None
        refunds=getattr(getattr(charge,"refunds",None),"data",None) or []
        last_adjustment=None; recorded_any=False
        for refund in refunds:
            adjustment,status=_record_stripe_adjustment(db,rental=rental,
                payment_intent_id=payment_intent_id,charge_id=str(getattr(charge,"id","") or ""),
                source_type="refund",source_object_id=str(getattr(refund,"id","") or ""),
                signed_amount_minor=-int(getattr(refund,"amount",0) or 0),
                currency=str(getattr(refund,"currency","") or ""),financial_state="refunded",
                source_created_at=_parse_stripe_timestamp(getattr(refund,"created",None)))
            if adjustment is not None: last_adjustment=adjustment
            if status=="recorded": recorded_any=True
        receipt_status=("recorded" if recorded_any else
            "unmatched_payment_intent" if rental is None else
            "duplicate_object" if refunds else "no_refund_objects")
        db.add(StripeAdjustmentEvent(stripe_event_id=event.id,
            adjustment_id=last_adjustment.id if last_adjustment else None,
            event_type=event.type,processing_status=receipt_status,
            error_code=None if last_adjustment else "unmatched",processed_at=utcnow()))
    elif event.type in {"charge.dispute.created","charge.dispute.closed",
                        "charge.dispute.funds_withdrawn","charge.dispute.funds_reinstated"}:
        dispute=event.data.object
        payment_intent_id=str(getattr(dispute,"payment_intent","") or "")
        rental=db.scalar(select(Rental).where(Rental.payment_intent_id==payment_intent_id)) if payment_intent_id else None
        if event.type=="charge.dispute.closed":
            financial_state="dispute_lost" if str(getattr(dispute,"status","")).lower()=="lost" else "dispute_won"
        else:
            financial_state=_DISPUTE_OPEN_STATES.get(event.type,"disputed")
        adjustment,status=_record_stripe_adjustment(db,rental=rental,
            payment_intent_id=payment_intent_id,charge_id=str(getattr(dispute,"charge","") or ""),
            source_type="dispute",source_object_id=str(getattr(dispute,"id","") or ""),
            signed_amount_minor=-int(getattr(dispute,"amount",0) or 0),
            currency=str(getattr(dispute,"currency","") or ""),financial_state=financial_state,
            source_created_at=_parse_stripe_timestamp(getattr(dispute,"created",None)))
        db.add(StripeAdjustmentEvent(stripe_event_id=event.id,
            adjustment_id=adjustment.id if adjustment else None,
            event_type=event.type,processing_status=status,
            error_code=None if adjustment else "unmatched",processed_at=utcnow()))
    db.add(StripeEvent(id=event.id,event_type=event.type))
    db.commit()
    if command:
        background_tasks.add_task(process_device_command,command.id)
    return {"received":True,"device_dispatch_queued":bool(command),"message":dispatch_message}

def _vendor_callback_token_ok(*candidates: str | None) -> bool:
    # The device-management dashboard may deliver the shared secret as an
    # Authorization: Bearer header, an X-Vendor-Token header, or - for dashboards
    # that can only store a plain callback URL - as a trailing path segment.
    # All three verify the same JUICED_VENDOR_CALLBACK_TOKEN in constant time.
    expected=os.getenv("JUICED_VENDOR_CALLBACK_TOKEN")
    if not expected:
        return False
    for candidate in candidates:
        if not candidate:
            continue
        token=candidate.removeprefix("Bearer ").strip()
        if token and hmac.compare_digest(token,expected):
            return True
    return False

@app.post("/api/v1/vendor/callback")
async def vendor_callback(request: Request, db: Session=Depends(get_db),
                          authorization: str | None=Header(default=None),
                          x_vendor_token: str | None=Header(default=None)):
    if not _vendor_callback_token_ok(authorization,x_vendor_token):
        raise HTTPException(401,"Vendor callback authentication failed")
    return await _process_vendor_callback(request,db)

@app.post("/api/v1/vendor/callback/{path_token}")
async def vendor_callback_path_token(path_token: str, request: Request, db: Session=Depends(get_db)):
    if not _vendor_callback_token_ok(path_token):
        raise HTTPException(401,"Vendor callback authentication failed")
    return await _process_vendor_callback(request,db)

async def _process_vendor_callback(request: Request, db: Session):
    raw=await request.body()
    if len(raw) > 16_384: raise HTTPException(413,"Vendor callback exceeds 16 KB")
    try: payload=parse_vendor_message(raw,request.headers.get("content-type",""))
    except (ValueError,UnicodeDecodeError): raise HTTPException(400,"Invalid TERMS callback payload")
    did=str(payload.get("DIDINFO") or payload.get("DID") or "")
    if not did: raise HTTPException(400,"Missing stable station DIDINFO")
    act=str(payload.get("ACT") or "unknown").lower()
    order=str(payload.get("ORDERID") or payload.get("ORDERID".lower()) or "")
    raw_status=payload.get("STATUS")
    try: status=int(raw_status) if raw_status is not None else None
    except (ValueError,TypeError): status=None
    # Use a supplier event identifier when present. For callbacks without one,
    # fingerprint state-changing events; heartbeat/login are periodic signals and
    # must not be suppressed merely because two consecutive payloads are equal.
    vendor_event_id=str(payload.get("EVENTID") or payload.get("EVENT_ID") or payload.get("MSGID") or "").strip()
    canonical_payload=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=False,default=str).encode("utf-8")
    if vendor_event_id:
        event_key=hashlib.sha256((did + ":" + vendor_event_id).encode("utf-8")).hexdigest()
    elif act in {"heartbeat","login"}:
        event_key=secrets.token_hex(32)
    else:
        event_key=hashlib.sha256(canonical_payload).hexdigest()
    if (vendor_event_id or act not in {"heartbeat","login"}) and db.scalar(
        select(DeviceEvent).where(DeviceEvent.event_key==event_key)
    ):
        return PlainTextResponse("success")
    machine=db.scalar(select(Machine).where(Machine.station_did==did))
    rental=None
    battery_id=str(payload.get("ID") or "")
    if act in {"rent_confirm","popup_confirm_with_cable"} and order:
        rental=db.scalar(select(Rental).where(Rental.device_order_id==order))
    elif act=="return_back" and battery_id:
        rental=db.scalar(select(Rental).where(Rental.station_did==did,Rental.battery_id==battery_id,Rental.status.in_(["active","expired","expired_pending_cutoff"])))
    db.add(DeviceEvent(event_key=event_key,station_did=did,rental_id=rental.id if rental else None,
        event_type=act,status_code=status,payload=payload))
    if machine and act in {"heartbeat","login","return_back","return_key"}:
        machine.last_heartbeat_at=utcnow()
        machine.status="online"
    if rental and act in {"rent_confirm","popup_confirm_with_cable"} and status==1 and rental.station_did==did:
        # A vendor callback is only valid after JUICED has durably recorded a
        # dispense request for this rental. Never accept unsolicited/stale
        # success callbacks as proof of a physical release.
        command=db.scalar(select(DeviceCommand).where(DeviceCommand.rental_id==rental.id))
        if not rental.dispense_requested_at or not command or command.status not in {"dispatching","accepted","awaiting_station","completed"}:
            raise HTTPException(409,"No matching JUICED dispense request is awaiting station confirmation")
        if rental.dispense_confirmed:
            # A repeated success callback must not overwrite the battery/slot
            # identity already correlated to this rental.
            db.rollback()
            return PlainTextResponse("success")
        rental.dispense_confirmed=True
        rental.battery_id=battery_id or rental.battery_id
        try: rental.slot_number=int(payload.get("SLOT")) if payload.get("SLOT") is not None else rental.slot_number
        except (ValueError,TypeError): pass
        if rental.battery_id and machine:
            battery=db.get(Battery,rental.battery_id)
            if not battery:
                battery=Battery(id=rental.battery_id,station_did=did,machine_id=machine.id)
                db.add(battery)
            battery.station_did=did
            battery.machine_id=machine.id
            battery.slot_number=rental.slot_number
            battery.status="rented"
            battery.last_rental_id=rental.id
            battery.last_seen_at=utcnow()
        reconcile_rental(rental)
    elif rental and act=="return_back" and rental.station_did==did:
        rental.status="returned"
        rental.returned_at=utcnow()
        battery=db.get(Battery,battery_id) if battery_id else None
        if battery:
            battery.status="available"
            battery.last_seen_at=utcnow()
    elif rental and rental.station_did == did and status in {3,7,8,30,31,32}:
        # Exception callbacks must be correlated to a JUICED-originated request
        # just like success callbacks. An unrelated/stale device event must not
        # mutate the state of a paid rental.
        command=db.scalar(select(DeviceCommand).where(DeviceCommand.rental_id==rental.id))
        if rental.dispense_requested_at and command and command.status in {"dispatching","accepted","awaiting_station","completed"}:
            rental.status="dispense_exception"
            command.status="uncertain"
            command.result_message=f"Vendor reported dispense exception status {status}."
    db.commit()
    # TERMS requires this exact plain-text acknowledgement to complete the callback.
    return PlainTextResponse("success")

def _bounded_env_int(name: str, *, default: int, minimum: int, maximum: int) -> int:
    """Read an optional integer setting without allowing bad config to break health reporting."""
    raw = os.getenv(name)
    try:
        value = int(raw) if raw is not None and raw.strip() else default
    except (TypeError, ValueError):
        value = default
    return min(maximum, max(minimum, value))


@app.get("/api/v1/admin/operations/status", dependencies=[Depends(require_admin)])
def admin_operations_status(db: Session=Depends(get_db)):
    """Read-only operational snapshot; never polls stations or dispatches work."""
    now = utcnow()
    heartbeat_timeout = _bounded_env_int("JUICED_HEARTBEAT_TIMEOUT_SECONDS", default=90, minimum=15, maximum=3600)
    stale_multiplier = _bounded_env_int("JUICED_STALE_HEARTBEAT_MULTIPLIER", default=2, minimum=1, maximum=10)
    unresolved_age = _bounded_env_int("JUICED_UNRESOLVED_RENTAL_ALERT_SECONDS", default=300, minimum=60, maximum=86400)

    station_counts = {"registered": 0, "online": 0, "late": 0, "stale": 0, "never_seen": 0}
    for machine in db.scalars(select(Machine)).all():
        if not machine.station_did:
            continue
        station_counts["registered"] += 1
        last = machine.last_heartbeat_at
        if last is None:
            station_counts["never_seen"] += 1
            continue
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        age_seconds = max(0, (now - last).total_seconds())
        if age_seconds <= heartbeat_timeout:
            station_counts["online"] += 1
        elif age_seconds > heartbeat_timeout * stale_multiplier:
            station_counts["stale"] += 1
        else:
            station_counts["late"] += 1

    unresolved_statuses = {
        "paid_waiting_for_dispense",
        "dispensed_waiting_for_payment",
        "dispense_exception",
    }
    unresolved = 0
    cutoff = now - timedelta(seconds=unresolved_age)
    for rental in db.scalars(select(Rental).where(Rental.status.in_(unresolved_statuses))).all():
        created_at = rental.created_at
        if created_at is None:
            continue
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if created_at <= cutoff:
            unresolved += 1

    alerts = []
    if station_counts["stale"]:
        alerts.append({"code": "station_heartbeat_stale", "severity": "warning", "count": station_counts["stale"]})
    if unresolved:
        alerts.append({"code": "rental_payment_dispense_mismatch", "severity": "critical", "count": unresolved})

    return {
        "api": "responding",
        "database": "connected",
        "checked_at": now.isoformat(),
        "stations": station_counts,
        "unresolved_rentals_over_threshold": unresolved,
        "thresholds": {
            "heartbeat_timeout_seconds": heartbeat_timeout,
            "stale_heartbeat_multiplier": stale_multiplier,
            "unresolved_rental_age_seconds": unresolved_age,
        },
        "alerts": alerts,
        "hardware_release_enabled": os.getenv("JUICED_HARDWARE_RELEASE_ENABLED", "false").lower() == "true",
        "physical_station_health_verified": False,
    }


@app.get("/api/v1/admin/summary", dependencies=[Depends(require_admin)])
def admin_summary(db: Session=Depends(get_db)):
    counts=dict(db.query(Rental.status,func.count(Rental.id)).group_by(Rental.status).all())
    machines=db.scalar(select(func.count(Machine.id))) or 0
    revenue=db.scalar(select(func.coalesce(func.sum(Rental.amount_minor),0)).where(Rental.payment_status=="succeeded")) or 0
    reconciled=Rental.payment_status=="succeeded"
    settled=Rental.fee_reconciliation_status=="reconciled"
    fee=db.scalar(select(func.coalesce(func.sum(Rental.stripe_fee_minor),0)).where(reconciled,settled)) or 0
    settled_net=db.scalar(select(func.coalesce(func.sum(Rental.net_after_stripe_minor),0)).where(reconciled,settled)) or 0
    location_share=db.scalar(select(func.coalesce(func.sum(Rental.location_commission_minor),0)).where(reconciled,settled)) or 0
    juiced_net=db.scalar(select(func.coalesce(func.sum(Rental.juiced_net_minor),0)).where(reconciled,settled)) or 0
    pending_fees=db.scalar(select(func.count(Rental.id)).where(reconciled,Rental.fee_reconciliation_status!="reconciled")) or 0
    pending_gross=db.scalar(select(func.coalesce(func.sum(Rental.amount_minor),0)).where(reconciled,Rental.fee_reconciliation_status!="reconciled")) or 0
    return {"machines":machines,"rentals_total":sum(counts.values()),"rentals_by_status":counts,
            "revenue_minor":revenue,"stripe_fee_minor":fee,"net_after_stripe_minor":settled_net,
            "location_commission_minor":location_share,"juiced_net_minor":juiced_net,
            "fee_reconciliation_pending_count":pending_fees,"fee_reconciliation_pending_gross_minor":pending_gross,
            "currency":"usd","vendor":vendor.readiness(),
            "hardware_release_enabled":os.getenv("JUICED_HARDWARE_RELEASE_ENABLED", "false").lower() == "true"}

@app.post("/api/v1/admin/rentals/{rental_id}/reconcile-fees", dependencies=[Depends(require_admin)])
def reconcile_rental_fees(rental_id: str, db: Session=Depends(get_db)):
    """Fetch the actual Stripe BalanceTransaction fee; leave unsettled charges pending."""
    rental=db.get(Rental,rental_id)
    if not rental:
        raise HTTPException(404,"Rental not found")
    if rental.payment_status != "succeeded" or not rental.payment_intent_id:
        raise HTTPException(409,"Only paid rentals with a PaymentIntent can be reconciled")
    if rental.fee_reconciliation_status == "reconciled":
        return {"rental_id":rental.id,"status":"reconciled","stripe_fee_minor":rental.stripe_fee_minor,
                "location_commission_minor":rental.location_commission_minor,"juiced_net_minor":rental.juiced_net_minor,
                "duplicate":True}
    if not stripe.api_key or not stripe.api_key.startswith("sk_test_"):
        raise HTTPException(503,"JUICED sandbox fee reconciliation requires a Stripe test secret key")
    try:
        details=retrieve_stripe_fee_details(rental.payment_intent_id)
    except Exception as exc:
        raise HTTPException(502,"Stripe fee provenance could not be verified; reconciliation remains pending") from exc
    if details is None:
        rental.fee_reconciliation_status="pending"
        db.commit()
        return {"rental_id":rental.id,"status":"pending","message":"Stripe BalanceTransaction fee is not available yet"}
    if details["currency"] != rental.currency.lower():
        raise HTTPException(502,"Stripe BalanceTransaction currency does not match the rental")
    if details.get("gross_minor") != rental.amount_minor:
        raise HTTPException(502,"Stripe gross amount does not match the rental amount")
    try:
        amounts=calculate_net_distribution(rental.amount_minor,details["fee_minor"])
    except ValueError as exc:
        raise HTTPException(502,"Stripe returned a fee inconsistent with the rental amount") from exc
    rental.stripe_charge_id=details["charge_id"]
    rental.stripe_balance_transaction_id=details["balance_transaction_id"]
    rental.stripe_fee_currency=details["currency"]
    rental.stripe_fee_minor=amounts["stripe_fee_minor"]
    rental.net_after_stripe_minor=amounts["net_after_stripe_minor"]
    rental.location_commission_minor=amounts["location_commission_minor"]
    rental.juiced_net_minor=amounts["juiced_net_minor"]
    rental.fee_reconciliation_status="reconciled"
    rental.fee_reconciled_at=utcnow()
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409,"Stripe Charge or BalanceTransaction is already reconciled to another rental") from exc
    return {"rental_id":rental.id,"status":"reconciled",**amounts,
            "charge_id":details["charge_id"],"balance_transaction_id":details["balance_transaction_id"]}


@app.get("/api/v1/admin/settlements", dependencies=[Depends(require_admin)])
def admin_settlements(start: str | None = None, end: str | None = None,
                      location_name: str | None = None, db: Session=Depends(get_db)):
    """Auditable paid-rental settlement totals by venue and optional date range."""
    def parse_bound(value: str | None, label: str):
        if value is None:
            return None
        try:
            parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
        except ValueError as exc:
            raise HTTPException(400,f"{label} must be an ISO-8601 timestamp") from exc
        if parsed.tzinfo is None:
            raise HTTPException(400,f"{label} must include a timezone")
        return parsed
    start_at=parse_bound(start,"start")
    end_at=parse_bound(end,"end")
    if (start_at is None) != (end_at is None):
        raise HTTPException(400,"Provide both start and end timestamps, or neither")
    if start_at and end_at and start_at >= end_at:
        raise HTTPException(400,"start must be earlier than end")

    base=select(Rental,Machine).join(Machine,Rental.machine_id==Machine.id)
    base=base.where(Rental.payment_status=="succeeded")
    if start_at:
        base=base.where(Rental.created_at>=start_at,Rental.created_at<end_at)
    if location_name:
        base=base.where(Machine.location_name==location_name)
    rows=db.execute(base.order_by(Rental.created_at)).all()
    totals={}
    details=[]
    for rental,machine in rows:
        if rental.fee_reconciliation_status!="reconciled":
            continue
        key=machine.location_name
        item=totals.setdefault(key,{"location_name":key,"rental_count":0,"gross_minor":0,
            "stripe_fee_minor":0,"net_after_stripe_minor":0,"location_commission_minor":0,"juiced_net_minor":0})
        item["rental_count"]+=1
        for field in ("amount_minor","stripe_fee_minor","net_after_stripe_minor","location_commission_minor","juiced_net_minor"):
            target={"amount_minor":"gross_minor"}.get(field,field)
            item[target]+=getattr(rental,field) or 0
        details.append({"rental_id":rental.id,"machine_id":machine.id,"location_name":key,
            "created_at":rental.created_at.isoformat() if rental.created_at else None,
            "currency":rental.currency,"gross_minor":rental.amount_minor,
            "stripe_fee_minor":rental.stripe_fee_minor,"net_after_stripe_minor":rental.net_after_stripe_minor,
            "location_commission_minor":rental.location_commission_minor,"juiced_net_minor":rental.juiced_net_minor,
            "stripe_charge_id":rental.stripe_charge_id,
            "stripe_balance_transaction_id":rental.stripe_balance_transaction_id})
    pending_stmt=select(func.count(Rental.id),func.coalesce(func.sum(Rental.amount_minor),0)).join(
        Machine,Rental.machine_id==Machine.id).where(
        Rental.payment_status=="succeeded",Rental.fee_reconciliation_status!="reconciled")
    if start_at:
        pending_stmt=pending_stmt.where(Rental.created_at>=start_at,Rental.created_at<end_at)
    if location_name:
        pending_stmt=pending_stmt.where(Machine.location_name==location_name)
    pending_count,pending_gross=db.execute(pending_stmt).one()
    def adj_scope(stmt):
        stmt=stmt.join(Rental,StripeFinancialAdjustment.rental_id==Rental.id).join(
            Machine,Rental.machine_id==Machine.id)
        if start_at: stmt=stmt.where(Rental.created_at>=start_at,Rental.created_at<end_at)
        if location_name: stmt=stmt.where(Machine.location_name==location_name)
        return stmt
    adj_count,adj_gross=db.execute(adj_scope(select(func.count(StripeFinancialAdjustment.id),
        func.coalesce(func.sum(StripeFinancialAdjustment.gross_amount_minor),0)))).one()
    adj_unsettled=db.execute(adj_scope(select(func.count(StripeFinancialAdjustment.id))).where(
        StripeFinancialAdjustment.fee_amount_minor.is_(None))).scalar()
    return {"currency":"usd","start":start_at.isoformat() if start_at else None,
        "end":end_at.isoformat() if end_at else None,"locations":list(totals.values()),
        "rentals":details,"pending_fee_rental_count":pending_count,
        "pending_fee_gross_minor":pending_gross,
        "adjustments":{"count":adj_count,"recorded_gross_minor":adj_gross,
            "fees_unsettled_count":adj_unsettled,
            "note":"Signed gross of recorded refund/dispute/reversal facts; fees and net are excluded until settled."}}


@app.get("/api/v1/admin/vendor-status", dependencies=[Depends(require_admin)])
def vendor_status(): return vendor.readiness()

@app.post("/api/v1/admin/rentals/{rental_id}/dispense", dependencies=[Depends(require_admin)])
def dispense_rental(rental_id: str, background_tasks: BackgroundTasks, db: Session=Depends(get_db)):
    rental=db.get(Rental,rental_id)
    if not rental: raise HTTPException(404,"Rental not found")
    if rental.payment_status!="succeeded": raise HTTPException(409,"Payment must be confirmed by Stripe webhook before requesting dispense")
    command,message=queue_dispense_command(rental,db)
    db.commit()
    if command:
        background_tasks.add_task(process_device_command,command.id)
    return {"queued":bool(command),"rental_id":rental.id,"device_order_id":rental.device_order_id,
            "message":message,"physical_dispense_confirmed":False}

@app.post("/api/v1/admin/vendor/query/{machine_id}", dependencies=[Depends(require_admin)])
def vendor_query(machine_id: str, db: Session=Depends(get_db)):
    machine=db.get(Machine,machine_id)
    if not machine or not machine.station_did: raise HTTPException(404,"Machine has no mapped station DID")
    result=vendor.dispatch("query_confirm",machine.station_did,{"slot":1})
    return {"accepted":result.accepted,"operation":result.operation,"message":result.message}

@app.post("/api/v1/admin/vendor/test-eject/{machine_id}", dependencies=[Depends(require_admin)])
def vendor_test_eject(machine_id: str, db: Session=Depends(get_db)):
    """Operator-only, deliberate single eject for hardware verification.

    Gated by the master hardware-release switch and admin auth. Sends one
    popup_confirm_with_cable (cable=3, universal) with a throwaway order id.
    This is a diagnostic; it is not part of the customer rental flow.
    """
    if os.getenv("JUICED_HARDWARE_RELEASE_ENABLED","false").lower() != "true":
        raise HTTPException(409,"Hardware release is locked by the JUICED master safety gate.")
    machine=db.get(Machine,machine_id)
    if not machine or not machine.station_did: raise HTTPException(404,"Machine has no mapped station DID")
    test_order=int(time.time())
    result=vendor.dispatch("popup_confirm_with_cable",machine.station_did,{"cable":3,"orderid":test_order})
    return {"accepted":result.accepted,"operation":result.operation,"message":result.message,"order_id":test_order}

@app.get("/admin/dashboard", response_class=HTMLResponse)
def dashboard():
    path=Path(__file__).resolve().parent.parent/"dashboard"/"index.html"
    if not path.exists(): raise HTTPException(404,"Dashboard asset missing")
    return path.read_text()
