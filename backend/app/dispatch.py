"""Durable outbox for station commands; never call the vendor inside Stripe webhook."""
import os
import secrets
import time
from datetime import timezone
from sqlalchemy import select
from .database import SessionLocal
from .models import DeviceCommand, Machine, Rental, utcnow
from .vendor_terms import VendorTermsClient

vendor = VendorTermsClient()

def queue_dispense_command(rental: Rental, db):
    if os.getenv("JUICED_HARDWARE_RELEASE_ENABLED", "false").lower() != "true":
        return None, "Hardware release is locked by the JUICED master safety gate."
    if rental.payment_status != "succeeded":
        return None, "Verified Stripe payment is required."
    if rental.dispense_confirmed:
        return None, "Physical dispense is already confirmed."
    if rental.dispense_requested_at:
        return None, "A dispense request already exists; reconcile station state before retrying."
    local_mode = os.getenv("JUICED_LOCAL_HARDWARE_ENABLED", "false").lower() == "true"
    if local_mode and not rental.slot_number:
        return None, "Independent local dispense requires a verified slot number."
    if not local_mode and not vendor.readiness()["live_commands_allowed"]:
        return None, vendor.readiness()["blocked_reason"]
    machine = db.get(Machine, rental.machine_id)
    if not machine or not rental.station_did or machine.station_did != rental.station_did:
        return None, "Rental station mapping is missing or does not match."
    existing = db.scalar(select(DeviceCommand).where(DeviceCommand.rental_id == rental.id))
    if existing:
        return None, "A station command already exists for this rental; reconcile it before retrying."
    command = DeviceCommand(
        id=secrets.token_hex(16), rental_id=rental.id, machine_id=rental.machine_id,
        station_did=rental.station_did,
        operation="release_slot" if local_mode else "popup_confirm_with_cable",
        params=({"slot_number":rental.slot_number,"cable_type":rental.cable_type,"rental_id":rental.id}
                if local_mode else {"cable": rental.cable_type, "orderid": int(rental.device_order_id)}),
        status="pending"
    )
    db.add(command)
    rental.status = "dispense_queued"
    db.flush()
    return command, "Dispense command queued; waiting for station acknowledgement."

def process_device_command(command_id: str):
    """Claim and send once. Ambiguous network outcomes are never auto-retried."""
    db = SessionLocal()
    try:
        command = db.scalar(select(DeviceCommand).where(DeviceCommand.id == command_id).with_for_update())
        if not command or command.status != "pending":
            return
        rental = db.get(Rental, command.rental_id)
        machine = db.scalar(select(Machine).where(Machine.id == command.machine_id).with_for_update())
        if os.getenv("JUICED_HARDWARE_RELEASE_ENABLED", "false").lower() != "true":
            command.status = "blocked"
            command.result_message = "Blocked by the JUICED master hardware-release safety gate."
            if rental and rental.payment_status == "succeeded":
                rental.status = "paid_waiting_for_dispense"
            db.commit()
            return
        if not rental or not machine or rental.payment_status != "succeeded" or rental.dispense_confirmed:
            command.status = "rejected"
            command.result_message = "Rental or machine state is not eligible for dispense."
            if rental: rental.status = "dispense_exception"
            db.commit()
            return
        if os.getenv("JUICED_LOCAL_HARDWARE_ENABLED", "false").lower() == "true":
            now = utcnow()
            command.status = "awaiting_station"
            command.attempts += 1
            machine.last_dispense_requested_at = now
            rental.dispense_requested_at = now
            rental.status = "dispense_request_pending"
            command.result_message = "Queued for JUICED-owned local station transport; awaiting station poll."
            db.commit()
            return
        if not vendor.readiness()["live_commands_allowed"]:
            # Leave pending. The worker can resume after the owner finishes vendor verification.
            return
        previous = machine.last_dispense_requested_at
        now = utcnow()
        if previous:
            if previous.tzinfo is None: previous = previous.replace(tzinfo=timezone.utc)
            if (now - previous).total_seconds() < 12:
                # Leave pending; a later worker poll will retry only before any network request.
                return
        # Persist the one-shot attempt before network I/O to prevent duplicate motor commands.
        command.status = "dispatching"
        command.attempts += 1
        machine.last_dispense_requested_at = now
        rental.dispense_requested_at = now
        rental.status = "dispense_request_pending"
        db.commit()
        result = vendor.dispatch(command.operation, command.station_did, command.params)
        command.status = "accepted" if result.accepted else "uncertain"
        command.result_message = (result.message or "")[:500]
        rental.status = "paid_waiting_for_dispense" if result.accepted else "dispense_request_uncertain"
        db.commit()
    except Exception:
        db.rollback()
        # If state was committed as dispatching, leave it there for manual reconciliation.
        raise
    finally:
        db.close()

def run_worker(poll_seconds: float = 3.0):
    while True:
        db = SessionLocal()
        try:
            command_id = db.scalar(
                select(DeviceCommand.id).where(DeviceCommand.status == "pending")
                .order_by(DeviceCommand.created_at).limit(1)
            )
        finally:
            db.close()
        if command_id:
            process_device_command(command_id)
        else:
            time.sleep(poll_seconds)
