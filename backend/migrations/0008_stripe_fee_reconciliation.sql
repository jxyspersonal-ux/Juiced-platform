-- Persist actual processor fees and the resulting venue / JUICED split.
-- Fees remain pending until Stripe exposes the BalanceTransaction fee.
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS stripe_charge_id VARCHAR(120);
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS stripe_balance_transaction_id VARCHAR(120);
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS stripe_fee_currency VARCHAR(3);
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS stripe_fee_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS net_after_stripe_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS location_commission_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS juiced_net_minor INTEGER;
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS fee_reconciliation_status VARCHAR(24) NOT NULL DEFAULT 'pending';
ALTER TABLE rentals ADD COLUMN IF NOT EXISTS fee_reconciled_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_rentals_fee_reconciliation_status
    ON rentals (fee_reconciliation_status);
CREATE UNIQUE INDEX IF NOT EXISTS uq_rentals_stripe_charge_id
    ON rentals (stripe_charge_id) WHERE stripe_charge_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS uq_rentals_stripe_balance_transaction_id
    ON rentals (stripe_balance_transaction_id) WHERE stripe_balance_transaction_id IS NOT NULL;
