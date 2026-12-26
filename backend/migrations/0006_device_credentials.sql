CREATE TABLE device_credentials (
 id VARCHAR(80) PRIMARY KEY,
 machine_id VARCHAR(80) NOT NULL REFERENCES machines(id),
 token_hash VARCHAR(64) NOT NULL UNIQUE,
 label VARCHAR(120),
 created_by VARCHAR(120) NOT NULL DEFAULT 'admin',
 created_at TIMESTAMP WITH TIME ZONE NOT NULL,
 last_used_at TIMESTAMP WITH TIME ZONE,
 expires_at TIMESTAMP WITH TIME ZONE,
 revoked_at TIMESTAMP WITH TIME ZONE
);
CREATE INDEX ix_device_credentials_machine_id ON device_credentials (machine_id);
CREATE INDEX ix_device_credentials_token_hash ON device_credentials (token_hash);
