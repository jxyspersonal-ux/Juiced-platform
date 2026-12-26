-- Apply once to databases created before the vendor dispense integration.
ALTER TABLE rentals ADD COLUMN battery_id VARCHAR(120);
ALTER TABLE rentals ADD COLUMN cable_type INTEGER NOT NULL DEFAULT 3;
ALTER TABLE machines ADD COLUMN last_dispense_requested_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_rentals_battery_id ON rentals (battery_id);
