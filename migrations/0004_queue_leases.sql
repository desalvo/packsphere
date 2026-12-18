-- Required before upgrading existing PostgreSQL installations from r23.
ALTER TABLE global_jobs ADD COLUMN IF NOT EXISTS lease_until TIMESTAMPTZ;
ALTER TABLE global_jobs ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE global_jobs ADD COLUMN IF NOT EXISTS last_error VARCHAR(500);
-- Legacy running tasks have no lease. Reset them to queued for safe recovery.
UPDATE global_jobs SET status='queued' WHERE status='running' AND lease_until IS NULL;
CREATE INDEX IF NOT EXISTS ix_global_jobs_lease ON global_jobs(status,lease_until);
