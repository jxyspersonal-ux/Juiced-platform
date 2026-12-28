-- Persist customer checkout idempotency across retries and process restarts.
-- Keep this DDL aligned with CustomerRentalRequest in app/models.py.
-- Apply once after 0006_device_credentials.sql.
CREATE TABLE customer_rental_requests (
    id SERIAL PRIMARY KEY,
    station_did VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_fingerprint VARCHAR(64) NOT NULL,
    rental_id VARCHAR(80) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    CONSTRAINT uq_customer_rental_station_key
        UNIQUE (station_did, idempotency_key)
);
CREATE INDEX ix_customer_rental_requests_station_did
    ON customer_rental_requests (station_did);
CREATE INDEX ix_customer_rental_requests_rental_id
    ON customer_rental_requests (rental_id);
