-- PostgreSQL migration: PackSphere audit r33
CREATE TABLE IF NOT EXISTS audit_records (
 id BIGSERIAL PRIMARY KEY,
 actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 tenant_id INTEGER REFERENCES tenants(id) ON DELETE SET NULL,
 action VARCHAR(80) NOT NULL,
 resource VARCHAR(300) NOT NULL,
 method VARCHAR(10) NOT NULL,
 status_code INTEGER NOT NULL,
 outcome VARCHAR(12) NOT NULL,
 ip_address VARCHAR(80),
 request_id VARCHAR(36) NOT NULL UNIQUE,
 occurred_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_audit_records_actor_id ON audit_records(actor_id);
CREATE INDEX IF NOT EXISTS ix_audit_records_tenant_id ON audit_records(tenant_id);
CREATE INDEX IF NOT EXISTS ix_audit_records_action ON audit_records(action);
CREATE INDEX IF NOT EXISTS ix_audit_records_outcome ON audit_records(outcome);
CREATE INDEX IF NOT EXISTS ix_audit_records_occurred_at ON audit_records(occurred_at);
-- retention and page size stored in server_options (defaults 365 days / 10 records)
