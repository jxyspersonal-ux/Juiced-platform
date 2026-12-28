CREATE TABLE batteries (
 id VARCHAR(120) PRIMARY KEY,
 station_did VARCHAR(120) NOT NULL,
 machine_id VARCHAR(80) NOT NULL,
 slot_number INTEGER,
 status VARCHAR(40) NOT NULL DEFAULT 'available',
 last_rental_id VARCHAR(80),
 last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL
);
CREATE INDEX ix_batteries_station_did ON batteries (station_did);
CREATE INDEX ix_batteries_machine_id ON batteries (machine_id);
CREATE INDEX ix_batteries_status ON batteries (status);
CREATE INDEX ix_batteries_last_rental_id ON batteries (last_rental_id);
