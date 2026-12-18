-- For an existing PostgreSQL installation; back up first.
ALTER TABLE users ADD COLUMN IF NOT EXISTS quota_bytes BIGINT;
ALTER TABLE tenants ALTER COLUMN quota_bytes DROP NOT NULL;
CREATE TABLE IF NOT EXISTS server_options (key VARCHAR(100) PRIMARY KEY, value BIGINT NOT NULL);
CREATE TABLE IF NOT EXISTS global_jobs (
 id SERIAL PRIMARY KEY,kind VARCHAR(64) NOT NULL,payload VARCHAR(2000) NOT NULL,
 status VARCHAR(20) NOT NULL DEFAULT 'queued',owner_id INTEGER REFERENCES users(id),
 started_at TIMESTAMPTZ,finished_at TIMESTAMPTZ,created_at TIMESTAMPTZ DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_global_jobs_status_id ON global_jobs(status,id);
-- Existing administrators receive unlimited quota. Non-administrators default to 5 GiB.
UPDATE users SET quota_bytes=5368709120 WHERE is_admin=false AND quota_bytes IS NULL;

ALTER TABLE artifacts ADD COLUMN IF NOT EXISTS uploader_id INTEGER REFERENCES users(id);
