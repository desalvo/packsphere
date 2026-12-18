-- Durable publication intents. Apply before enabling the publication journal.
CREATE TABLE IF NOT EXISTS publication_intents (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    operation_key VARCHAR(128) NOT NULL,
    digest VARCHAR(64) NOT NULL,
    size BIGINT NOT NULL CHECK (size >= 0),
    state VARCHAR(16) NOT NULL CHECK (state IN ('prepared','stored','committed','failed')),
    updated_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_publication_intent_key UNIQUE (tenant_id, operation_key)
);
CREATE INDEX IF NOT EXISTS ix_publication_intents_tenant_id ON publication_intents(tenant_id);
CREATE INDEX IF NOT EXISTS ix_publication_intents_recovery ON publication_intents(state, updated_at);
