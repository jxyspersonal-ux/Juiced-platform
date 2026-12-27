ALTER TABLE machines ADD COLUMN hardware_model VARCHAR(80);
ALTER TABLE machines ADD COLUMN hardware_serial_number VARCHAR(120);
CREATE UNIQUE INDEX uq_machines_hardware_serial_number
    ON machines (hardware_serial_number);
