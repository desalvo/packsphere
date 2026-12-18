-- PackSphere 0.1.0-r30 - PostgreSQL migration, apply once before deployment.
CREATE TABLE IF NOT EXISTS storage_reservations (
 id VARCHAR(36) PRIMARY KEY,
 tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 user_id INTEGER REFERENCES users(id),
 idempotency_key VARCHAR(128) NOT NULL,
 bytes_reserved BIGINT NOT NULL CHECK (bytes_reserved > 0),
 state VARCHAR(16) NOT NULL DEFAULT 'reserved',
 expires_at TIMESTAMPTZ NOT NULL,
 created_at TIMESTAMPTZ DEFAULT now(),
 CONSTRAINT uq_storage_reservation_idempotency UNIQUE (tenant_id,idempotency_key)
);
CREATE INDEX IF NOT EXISTS ix_storage_reservations_tenant_id ON storage_reservations(tenant_id);
CREATE INDEX IF NOT EXISTS ix_storage_reservations_user_id ON storage_reservations(user_id);
CREATE INDEX IF NOT EXISTS ix_storage_reservations_expiring ON storage_reservations(expires_at) WHERE state='reserved';
