from datetime import datetime, timezone
from sqlalchemy import String, Integer, DateTime, Boolean, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

def utcnow():
    return datetime.now(timezone.utc)

class Rental(Base):
    __tablename__ = "rentals"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    machine_id: Mapped[str] = mapped_column(String(80), index=True)
    station_did: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    slot_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    battery_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    cable_type: Mapped[int] = mapped_column(Integer, default=3)
    amount_minor: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="usd")
    duration_minutes: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40), default="awaiting_payment", index=True)
    payment_intent_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    payment_status: Mapped[str] = mapped_column(String(40), default="unpaid")
    stripe_charge_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    stripe_balance_transaction_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    stripe_fee_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    stripe_fee_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    net_after_stripe_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    location_commission_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    juiced_net_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fee_reconciliation_status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    fee_reconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    device_order_id: Mapped[str | None] = mapped_column(String(80), unique=True, nullable=True)
    dispense_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    dispense_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class DeviceEvent(Base):
    __tablename__ = "device_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_key: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    station_did: Mapped[str] = mapped_column(String(120), index=True)
    rental_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    event_type: Mapped[str] = mapped_column(String(60))
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    payload: Mapped[dict] = mapped_column(JSON)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class StripeEvent(Base):
    __tablename__ = "stripe_events"
    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(120))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Machine(Base):
    __tablename__ = "machines"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    station_did: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    location_name: Mapped[str] = mapped_column(String(160), default="Unassigned")
    status: Mapped[str] = mapped_column(String(40), default="unconfigured")
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_dispense_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class DeviceCommand(Base):
    __tablename__ = "device_commands"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    rental_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    machine_id: Mapped[str] = mapped_column(String(80), index=True)
    station_did: Mapped[str] = mapped_column(String(120), index=True)
    operation: Mapped[str] = mapped_column(String(80))
    params: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(40), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    result_message: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Battery(Base):
    __tablename__ = "batteries"
    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    station_did: Mapped[str] = mapped_column(String(120), index=True)
    machine_id: Mapped[str] = mapped_column(String(80), index=True)
    slot_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="available", index=True)
    last_rental_id: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DeviceCredential(Base):
    __tablename__ = "device_credentials"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    machine_id: Mapped[str] = mapped_column(String(80), ForeignKey("machines.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), default="admin")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomerRentalRequest(Base):
    __tablename__ = "customer_rental_requests"
    __table_args__ = (UniqueConstraint("station_did", "idempotency_key", name="uq_customer_rental_station_key"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_did: Mapped[str] = mapped_column(String(120), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120))
    request_fingerprint: Mapped[str] = mapped_column(String(64))
    rental_id: Mapped[str] = mapped_column(String(80), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


<<<<<<< HEAD
class RateLimitBucket(Base):
    __tablename__ = "rate_limit_buckets"
    bucket_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start_epoch: Mapped[int] = mapped_column(Integer, primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
=======
class StripeFinancialAdjustment(Base):
    """Immutable source-object accounting fact; amounts are signed minor units."""
    __tablename__ = "stripe_financial_adjustments"
    __table_args__ = (
        UniqueConstraint("source_type", "source_object_id", name="uq_stripe_adjustment_source_object"),
    )
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    rental_id: Mapped[str] = mapped_column(String(80), ForeignKey("rentals.id"), index=True)
    payment_intent_id: Mapped[str] = mapped_column(String(120), index=True)
    charge_id: Mapped[str] = mapped_column(String(120), index=True)
    source_type: Mapped[str] = mapped_column(String(32))
    source_object_id: Mapped[str] = mapped_column(String(120))
    currency: Mapped[str] = mapped_column(String(3))
    gross_amount_minor: Mapped[int] = mapped_column(Integer)
    fee_amount_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    net_amount_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    venue_share_delta_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    juiced_share_delta_minor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    financial_state: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    processing_status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    source_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StripeAdjustmentEvent(Base):
    """Idempotent webhook receipt history for refund/dispute/reversal object updates."""
    __tablename__ = "stripe_adjustment_events"
    stripe_event_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    adjustment_id: Mapped[str | None] = mapped_column(
        String(80), ForeignKey("stripe_financial_adjustments.id"), nullable=True, index=True
    )
    event_type: Mapped[str] = mapped_column(String(120))
    processing_status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
>>>>>>> origin/integration/pricing-webhook-safe
