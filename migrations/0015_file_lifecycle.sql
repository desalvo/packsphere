-- Additive, preserving active artifacts, audit history and tenant slug uniqueness.
CREATE TABLE IF NOT EXISTS artifact_trash (
    id VARCHAR(32) PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    uploader_id INTEGER REFERENCES users(id),
    name VARCHAR(250) NOT NULL,
    sha256 VARCHAR(64) NOT NULL,
    size BIGINT NOT NULL,
    visibility VARCHAR(10) NOT NULL,
    reason VARCHAR(16) NOT NULL,
    deleted_at TIMESTAMPTZ NOT NULL,
    purge_after TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_artifact_trash_expiry ON artifact_trash(tenant_id, purge_after);
CREATE INDEX IF NOT EXISTS ix_artifact_trash_object ON artifact_trash(tenant_id, sha256);
CREATE TABLE IF NOT EXISTS retired_tenants (
    tenant_id INTEGER PRIMARY KEY REFERENCES tenants(id),
    actor_id INTEGER NOT NULL REFERENCES users(id),
    retired_at TIMESTAMPTZ NOT NULL
);
