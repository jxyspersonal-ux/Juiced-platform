import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Rental, Machine, StripeFinancialAdjustment, StripeAdjustmentEvent


@pytest.fixture()
def ledger_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = sessions()
    db.add(Machine(id="machine-ledger", name="Ledger test venue", station_did="DID-LEDGER"))
    db.add(Rental(id="rental-ledger", machine_id="machine-ledger", amount_minor=900,
                  duration_minutes=60, currency="usd", payment_intent_id="pi-ledger",
                  payment_status="succeeded"))
    db.commit()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def make_adjustment(**overrides):
    values = {
        "id": "adjustment-refund-1",
        "rental_id": "rental-ledger",
        "payment_intent_id": "pi-ledger",
        "charge_id": "ch-ledger",
        "source_type": "refund",
        "source_object_id": "re_123",
        "currency": "usd",
        "gross_amount_minor": -300,
        "fee_amount_minor": None,
        "net_amount_minor": None,
        "financial_state": "pending",
        "processing_status": "pending",
    }
    values.update(overrides)
    return StripeFinancialAdjustment(**values)


def test_adjustment_preserves_signed_amount_and_unknown_settlement_as_null(ledger_session):
    row = make_adjustment()
    ledger_session.add(row)
    ledger_session.commit()
    saved = ledger_session.get(StripeFinancialAdjustment, row.id)
    assert saved.gross_amount_minor == -300
    assert saved.fee_amount_minor is None
    assert saved.net_amount_minor is None
    assert saved.financial_state == "pending"
    assert saved.processing_status == "pending"


def test_same_stripe_source_object_cannot_be_applied_twice(ledger_session):
    ledger_session.add(make_adjustment())
    ledger_session.commit()
    ledger_session.add(make_adjustment(id="adjustment-refund-duplicate"))
    with pytest.raises(IntegrityError):
        ledger_session.commit()


def test_webhook_event_receipt_is_idempotent(ledger_session):
    ledger_session.add(make_adjustment())
    ledger_session.add(StripeAdjustmentEvent(
        stripe_event_id="evt_refund_updated_1",
        adjustment_id="adjustment-refund-1",
        event_type="refund.updated",
        processing_status="pending",
    ))
    ledger_session.commit()
    ledger_session.add(StripeAdjustmentEvent(
        stripe_event_id="evt_refund_updated_1",
        adjustment_id="adjustment-refund-1",
        event_type="refund.updated",
        processing_status="pending",
    ))
    with pytest.raises(IntegrityError):
        ledger_session.commit()


def test_distinct_events_can_update_the_same_financial_object(ledger_session):
    ledger_session.add(make_adjustment())
    ledger_session.add_all([
        StripeAdjustmentEvent(stripe_event_id="evt_refund_created", adjustment_id="adjustment-refund-1",
                              event_type="refund.created"),
        StripeAdjustmentEvent(stripe_event_id="evt_refund_updated", adjustment_id="adjustment-refund-1",
                              event_type="refund.updated"),
    ])
    ledger_session.commit()
    assert ledger_session.query(StripeAdjustmentEvent).count() == 2
    assert ledger_session.query(StripeFinancialAdjustment).count() == 1
