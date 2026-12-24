-- New clocks are enrolled explicitly. No retrospective usage is inferred.
CREATE TABLE IF NOT EXISTS storage_clocks (
    tenant_id INTEGER PRIMARY KEY REFERENCES tenants(id),
    next_hour TIMESTAMPTZ NOT NULL,
    byte_count BIGINT NOT NULL,
    remainder BIGINT NOT NULL
);
CREATE TABLE IF NOT EXISTS storage_deltas (
    event_key VARCHAR(143) PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES storage_clocks(tenant_id),
    observed_at TIMESTAMPTZ NOT NULL,
    byte_count BIGINT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_storage_deltas_tenant_id ON storage_deltas (tenant_id);
