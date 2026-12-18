-- Align PostgreSQL columns with enqueue_in_transaction validation.
-- Applies safely to rows written using the previous smaller contract.
ALTER TABLE global_jobs ALTER COLUMN kind TYPE VARCHAR(80);
ALTER TABLE global_jobs ALTER COLUMN payload TYPE VARCHAR(65536);
