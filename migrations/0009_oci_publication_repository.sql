-- Persist exact OCI repository identity for safe post-crash verification.
ALTER TABLE publication_intents ADD COLUMN IF NOT EXISTS repository VARCHAR(255);
CREATE INDEX IF NOT EXISTS ix_publication_intents_oci_recovery ON publication_intents(tenant_id, repository, state);
