-- PostgreSQL upgrade from PackSphere 0.1.0-r14; run once before r15 rollout.
ALTER TABLE outbox_events ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE outbox_events ADD COLUMN IF NOT EXISTS next_attempt_at TIMESTAMPTZ;
ALTER TABLE outbox_events ADD COLUMN IF NOT EXISTS dead_letter BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE outbox_events ADD COLUMN IF NOT EXISTS last_error VARCHAR(500);
CREATE INDEX IF NOT EXISTS ix_outbox_ready ON outbox_events (delivered, dead_letter, next_attempt_at, id);
