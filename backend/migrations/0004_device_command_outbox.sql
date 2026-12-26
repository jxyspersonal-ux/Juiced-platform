CREATE TABLE device_commands (
    id VARCHAR(80) PRIMARY KEY,
    rental_id VARCHAR(80) NOT NULL UNIQUE,
    machine_id VARCHAR(80) NOT NULL,
    station_did VARCHAR(120) NOT NULL,
    operation VARCHAR(80) NOT NULL,
    params JSON NOT NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    result_message VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);
CREATE INDEX ix_device_commands_rental_id ON device_commands (rental_id);
CREATE INDEX ix_device_commands_machine_id ON device_commands (machine_id);
CREATE INDEX ix_device_commands_station_did ON device_commands (station_did);
CREATE INDEX ix_device_commands_status ON device_commands (status);
