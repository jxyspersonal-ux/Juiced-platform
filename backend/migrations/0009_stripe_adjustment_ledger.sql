-- Immutable Stripe refund/dispute/reversal facts and idempotent event receipts.
-- Signed amounts preserve direction; NULL fee/net means authoritative settlement data
-- has not yet been retrieved and must not be treated as zero.
CREATE TABLE IF NOT EXISTS stripe_financial_adjustments (
    id VARCHAR(80) PRIMARY KEY,
    rental_id VARCHAR(80) NOT NULL REFERENCES rentals(id),
    payment_intent_id VARCHAR(120) NOT NULL,
    charge_id VARCHAR(120) NOT NULL,
    source_type VARCHAR(32) NOT NULL,
    source_object_id VARCHAR(120) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    gross_amount_minor INTEGER NOT NULL,
    fee_amount_minor INTEGER,
    net_amount_minor INTEGER,
    venue_share_delta_minor INTEGER,
    juiced_share_delta_minor INTEGER,
    financial_state VARCHAR(24) NOT NULL DEFAULT 'pending',
    processing_status VARCHAR(24) NOT NULL DEFAULT 'pending',
    source_created_at TIMESTAMP WITH TIME ZONE,
    verified_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_stripe_adjustment_source_object UNIQUE (source_type, source_object_id)
);
CREATE INDEX IF NOT EXISTS ix_stripe_adjustments_rental_id
    ON stripe_financial_adjustments (rental_id);
CREATE INDEX IF NOT EXISTS ix_stripe_adjustments_payment_intent_id
    ON stripe_financial_adjustments (payment_intent_id);
CREATE INDEX IF NOT EXISTS ix_stripe_adjustments_charge_id
    ON stripe_financial_adjustments (charge_id);
CREATE INDEX IF NOT EXISTS ix_stripe_adjustments_financial_state
    ON stripe_financial_adjustments (financial_state);
CREATE INDEX IF NOT EXISTS ix_stripe_adjustments_processing_status
    ON stripe_financial_adjustments (processing_status);

CREATE TABLE IF NOT EXISTS stripe_adjustment_events (
    stripe_event_id VARCHAR(120) PRIMARY KEY,
    adjustment_id VARCHAR(80) REFERENCES stripe_financial_adjustments(id),
    event_type VARCHAR(120) NOT NULL,
    processing_status VARCHAR(24) NOT NULL DEFAULT 'pending',
    error_code VARCHAR(80),
    received_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP WITH TIME ZONE
);
CREATE INDEX IF NOT EXISTS ix_stripe_adjustment_events_adjustment_id
    ON stripe_adjustment_events (adjustment_id);
CREATE INDEX IF NOT EXISTS ix_stripe_adjustment_events_processing_status
    ON stripe_adjustment_events (processing_status);
