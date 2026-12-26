import os, json, hmac, hashlib, secrets
from datetime import timedelta
from pathlib import Path
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, func
import stripe
from .database import Base, engine, get_db
from .models import Rental, DeviceEvent, StripeEvent, Machine, utcnow
from .security import require_admin, require_device
from .vendor_terms import VendorTermsClient

app = FastAPI(title="JUICED API", version="0.2.0")
Base.metadata.create_all(bind=engine)
stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
vendor = VendorTermsClient()

class RentalCreate(BaseModel):
    id: str = Field(min_length=8, max_length=80)
    machine_id: str = Field(min_length=2, max_length=80)
    amount_minor: int = Field(gt=0, le=100000)
    duration_minutes: int = Field(gt=0, le=1440)
    station_did: str | None = None
    slot_number: int | None = Field(default=None, ge=1, le=1000)

class MachineCreate(BaseModel):
    id: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=1, max_length=120)
    location_name: str = Field(default="Unassigned", max_length=160)
    station_did: str | None = None

def serialize_rental(r):
    return {"id":r.id,"machine_id":r.machine_id,"station_did":r.station_did,"slot_number":r.slot_number,
            "amount_minor":r.amount_minor,"currency":r.currency,"duration_minutes":r.duration_minutes,
            "status":r.status,"payment_status":r.payment_status,"payment_intent_id":r.payment_intent_id,
            "device_order_id":r.device_order_id,"dispense_confirmed":r.dispense_confirmed,
            "activated_at":r.activated_at.isoformat() if r.activated_at else None,
            "expires_at":r.expires_at.isoformat() if r.expires_at else None,
            "returned_at":r.returned_at.isoformat() if r.returned_at else None,
            "created_at":r.created_at.isoformat() if r.created_at else None}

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

@app.get("/health")
def health():
    return {"ok":True,"service":"juiced-api","version":"0.2.0","vendor":vendor.readiness()}

@app.post("/api/v1/admin/machines", dependencies=[Depends(require_admin)])
def create_machine(body: MachineCreate, db: Session=Depends(get_db)):
    if db.get(Machine,body.id): raise HTTPException(409,"Machine already exists")
    row=Machine(**body.model_dump()); db.add(row); db.commit()
    return {"id":row.id,"name":row.name,"location_name":row.location_name,"station_did":row.station_did,"status":row.status}

@app.post("/api/v1/admin/rentals", dependencies=[Depends(require_admin)])
def create_rental(body: RentalCreate, db: Session=Depends(get_db)):
    if db.get(Rental,body.id): raise HTTPException(409,"Rental already exists")
    machine=db.get(Machine,body.machine_id)
    if not machine: raise HTTPException(404,"Machine not found")
    data=body.model_dump()
    if data.get("station_did") and machine.station_did and data["station_did"] != machine.station_did:
        raise HTTPException(409,"Rental station DID does not match machine mapping")
    data["station_did"]=data.get("station_did") or machine.station_did
    row=Rental(**data,device_order_id=str(int(secrets.token_hex(5),16)))
    db.add(row); db.commit(); db.refresh(row)
    return serialize_rental(row)

@app.get("/api/v1/admin/rentals", dependencies=[Depends(require_admin)])
def list_rentals(limit: int=100, db: Session=Depends(get_db)):
    rows=db.scalars(select(Rental).order_by(Rental.created_at.desc()).limit(min(max(limit,1),500))).all()
    return [serialize_rental(r) for r in rows]

@app.get("/api/v1/admin/machines", dependencies=[Depends(require_admin)])
def list_machines(db: Session=Depends(get_db)):
    rows=db.scalars(select(Machine).order_by(Machine.name)).all()
    return [{"id":m.id,"name":m.name,"location_name":m.location_name,"station_did":m.station_did,"status":m.status,"last_heartbeat_at":m.last_heartbeat_at.isoformat() if m.last_heartbeat_at else None} for m in rows]

@app.post("/api/v1/terminal/connection-token", dependencies=[Depends(require_device)])
def terminal_connection_token():
    if not stripe.api_key or not stripe.api_key.startswith("sk_test_"): raise HTTPException(503,"JUICED sandbox requires a Stripe test secret key (sk_test_...). Live keys are blocked.")
    location=os.getenv("STRIPE_TERMINAL_LOCATION_ID")
    if not location: raise HTTPException(503,"Stripe Terminal Location is not configured")
    try:
        token=stripe.terminal.ConnectionToken.create(location=location)
        return {"secret":token.secret}
    except Exception as exc:
        raise HTTPException(502,"Stripe Terminal connection token could not be created") from exc

@app.post("/api/v1/rentals/{rental_id}/payment-intent", dependencies=[Depends(require_device)])
def create_payment_intent(rental_id: str, db: Session=Depends(get_db)):
    if not stripe.api_key: raise HTTPException(503,"Stripe server credentials are not configured")
    rental=db.get(Rental,rental_id)
    if not rental: raise HTTPException(404,"Rental not found")
    if rental.payment_intent_id:
        try:
            pi=stripe.PaymentIntent.retrieve(rental.payment_intent_id)
            if pi.status in {"requires_payment_method","requires_confirmation","requires_action","processing"}:
                return {"client_secret":pi.client_secret,"amount_minor":rental.amount_minor,"currency":rental.currency,"payment_intent_id":pi.id}
            if pi.status=="succeeded":
                rental.payment_status="succeeded"; reconcile_rental(rental); db.commit()
                raise HTTPException(409,"Payment already succeeded; reconcile the existing rental")
        except stripe.error.StripeError as exc:
            raise HTTPException(502,"Could not retrieve existing payment") from exc
    if rental.status not in {"awaiting_payment","paid_waiting_for_dispense"}:
        raise HTTPException(409,"Rental is not eligible for a new payment")
    try:
        pi=stripe.PaymentIntent.create(amount=rental.amount_minor,currency=rental.currency,
            payment_method_types=["card_present"],capture_method="automatic",
            metadata={"rental_id":rental.id,"machine_id":rental.machine_id},
            idempotency_key="juiced-rental-"+rental.id)
    except Exception as exc:
        raise HTTPException(502,"Stripe PaymentIntent creation failed") from exc
    rental.payment_intent_id=pi.id; db.commit()
    return {"client_secret":pi.client_secret,"amount_minor":rental.amount_minor,"currency":rental.currency,"payment_intent_id":pi.id}

@app.post("/api/v1/stripe/webhook")
async def stripe_webhook(request: Request, db: Session=Depends(get_db), stripe_signature: str | None=Header(default=None)):
    secret=os.getenv("STRIPE_WEBHOOK_SECRET")
    if not secret: raise HTTPException(503,"Stripe webhook signing secret is not configured")
    try: event=stripe.Webhook.construct_event(await request.body(),stripe_signature,secret)
    except Exception: raise HTTPException(400,"Invalid Stripe webhook signature")
    if db.get(StripeEvent,event.id): return {"received":True,"duplicate":True}
        db.add(StripeEvent(id=event.id,event_type=event.type))
        if event.type in {"payment_intent.succeeded","payment_intent.payment_failed","payment_intent.canceled"}:
            obj=event.data.object; rental_id=(obj.metadata or {}).get("rental_id")
            rental=db.get(Rental,rental_id) if rental_id else None
            if rental and rental.payment_intent_id==obj.id:
                rental.payment_status="succeeded" if event.type=="payment_intent.succeeded" else "failed"
                reconcile_rental(rental)
    db.commit()
    return {"received":True}

@app.post("/api/v1/vendor/callback")
async def vendor_callback(request: Request, db: Session=Depends(get_db), authorization: str | None=Header(default=None)):
    expected=os.getenv("JUICED_VENDOR_CALLBACK_TOKEN")
    provided=authorization.removeprefix("Bearer ").strip() if authorization else ""
    if not expected or not hmac.compare_digest(provided,expected):
        raise HTTPException(401,"Vendor callback authentication failed")
    try: payload=await request.json()
    except Exception: raise HTTPException(400,"Invalid JSON")
    did=str(payload.get("DIDINFO") or payload.get("did") or "")
    if not did: raise HTTPException(400,"Missing station identity")
    order=str(payload.get("orderid") or "")
    raw=payload.get("STATUS",payload.get("status"))
    try: status=int(raw) if raw is not None else None
    except (ValueError,TypeError): status=None
    key=str(payload.get("event_id") or hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest())
    if db.scalar(select(DeviceEvent).where(DeviceEvent.event_key==key)): return {"received":True,"duplicate":True}
    rental=db.scalar(select(Rental).where(Rental.device_order_id==order)) if order else None
    db.add(DeviceEvent(event_key=key,station_did=did,rental_id=rental.id if rental else None,
        event_type="dispense_callback" if status is not None else "device_event",status_code=status,payload=payload))
    machine=db.scalar(select(Machine).where(Machine.station_did==did))
    if machine: machine.last_heartbeat_at=utcnow(); machine.status="online"
    if rental and rental.station_did==did and status==1:
        rental.dispense_confirmed=True; reconcile_rental(rental)
    elif rental and status in {3,7,8,30,31,32}:
        rental.status="dispense_exception"
    db.commit()
    return {"received":True,"matched_rental":bool(rental),"dispense_confirmed":bool(rental and rental.dispense_confirmed)}

@app.get("/api/v1/admin/summary", dependencies=[Depends(require_admin)])
def admin_summary(db: Session=Depends(get_db)):
    counts=dict(db.query(Rental.status,func.count(Rental.id)).group_by(Rental.status).all())
    machines=db.scalar(select(func.count(Machine.id))) or 0
    revenue=db.scalar(select(func.coalesce(func.sum(Rental.amount_minor),0)).where(Rental.payment_status=="succeeded")) or 0
    return {"machines":machines,"rentals_total":sum(counts.values()),"rentals_by_status":counts,"revenue_minor":revenue,"currency":"usd","vendor":vendor.readiness()}

@app.get("/api/v1/admin/vendor-status", dependencies=[Depends(require_admin)])
def vendor_status(): return vendor.readiness()

@app.post("/api/v1/admin/vendor/query/{machine_id}", dependencies=[Depends(require_admin)])
def vendor_query(machine_id: str, db: Session=Depends(get_db)):
    machine=db.get(Machine,machine_id)
    if not machine or not machine.station_did: raise HTTPException(404,"Machine has no mapped station DID")
    result=vendor.dispatch("query_confirm",machine.station_did,{})
    return {"accepted":result.accepted,"operation":result.operation,"message":result.message}

@app.get("/admin/dashboard", response_class=HTMLResponse)
def dashboard():
    path=Path(__file__).resolve().parent.parent/"dashboard"/"index.html"
    if not path.exists(): raise HTTPException(404,"Dashboard asset missing")
    return path.read_text()
