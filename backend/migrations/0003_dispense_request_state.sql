-- Apply once to databases that already have the vendor dispense columns.
ALTER TABLE rentals ADD COLUMN dispense_requested_at TIMESTAMP WITH TIME ZONE;
