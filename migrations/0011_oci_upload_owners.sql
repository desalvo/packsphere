-- Additive upgrade. Existing OCI uploads have no trustworthy uploader attribution.
CREATE TABLE IF NOT EXISTS oci_upload_owners (
    event_key VARCHAR(143) PRIMARY KEY,
    intent_id VARCHAR(36) NOT NULL UNIQUE REFERENCES publication_intents(id),
    user_id INTEGER NOT NULL REFERENCES users(id)
);
CREATE INDEX IF NOT EXISTS ix_oci_upload_owners_user_id ON oci_upload_owners (user_id);
