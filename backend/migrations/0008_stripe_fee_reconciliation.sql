-- Persist actual processor fees and the resulting venue / JUICED split.
-- Fees remain pending until Stripe exposes the BalanceTransaction fee.
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS stripe_fee_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS net_after_stripe_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS location_commission_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS juiced_net_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS fee_reconciliation_status VARCHAR(24) NOT NULL DEFAULT 'pending';
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS fee_reconciled_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_rentals_fee_reconciliation_status
    ON rentals (fee_reconciliation_status);
