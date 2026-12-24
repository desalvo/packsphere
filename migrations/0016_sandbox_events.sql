-- No connection to the usage ledger, balances, receipts or tax submissions.
CREATE TABLE IF NOT EXISTS sandbox_events (
    id SERIAL PRIMARY KEY,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    subscription_id VARCHAR(32) NOT NULL,
    request_id VARCHAR(80) NOT NULL,
    sequence INTEGER NOT NULL,
    event_key VARCHAR(68) NOT NULL UNIQUE,
    payload VARCHAR(2048) NOT NULL,
    status VARCHAR(16) NOT NULL,
    cycles INTEGER NOT NULL,
    paid_cents BIGINT NOT NULL,
    invoice_status VARCHAR(16) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, request_id),
    UNIQUE (tenant_id, subscription_id, sequence)
);
