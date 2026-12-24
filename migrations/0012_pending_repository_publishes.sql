-- Additive migration. Do not infer publication success from older build directories.
CREATE TABLE IF NOT EXISTS pending_repository_publishes (
    generation VARCHAR(32) PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    coordinates VARCHAR(256) NOT NULL,
    previous VARCHAR(32),
    UNIQUE (tenant_id, coordinates)
);
