-- Add durable station-scoped idempotency records for customer rental creation.
-- Apply once to existing PostgreSQL databases before deploying the idempotent
-- POST /api/v1/device/rentals implementation. Fresh databases also receive this
-- table from SQLAlchemy metadata creation at API startup.
CREATE TABLE customer_rental_requests (
    id BIGSERIAL PRIMARY KEY,
    station_did VARCHAR(120) NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    request_fingerprint VARCHAR(64) NOT NULL,
    rental_id VARCHAR(80) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);
ALTER TABLE customer_rental_requests
    ADD CONSTRAINT uq_customer_rental_station_key
    UNIQUE (station_did, idempotency_key);
CREATE INDEX ix_customer_rental_requests_station_did
    ON customer_rental_requests (station_did);
CREATE INDEX ix_customer_rental_requests_rental_id
    ON customer_rental_requests (rental_id);
