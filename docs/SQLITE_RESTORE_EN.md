# Verified offline SQLite restore (0.1.0-r63)

PackSphere can verify an existing SQLite database backup in the backup catalog and restore it **to a new local database file**. This operation does not restore artifacts, OCI blobs, PostgreSQL, encryption keys, container volumes, external objects, tenant files, or Kubernetes resources. It is not a substitute for a full disaster-recovery plan.

## Procedure

1. Stop application and maintenance processes before planning a database switch. Keep the running database and source backup unchanged.
2. List available database backup IDs in the administrative backup catalog.
3. Set the same `PACKSPHERE_DATABASE_URL`, `PACKSPHERE_STORAGE_ROOT` and backup settings as the source deployment to access the catalog and backup file.
4. Verify a backup: `packsphere-backup-restore 12`. The command validates the backup catalog metadata, byte count, SHA-256 and SQLite `PRAGMA integrity_check`. A malformed or damaged backup is rejected.
5. Restore to an **unused path** within an existing directory: `packsphere-backup-restore 12 --restore-to /srv/packsphere/restore/new-database.sqlite3`.
6. Confirm the resulting file's integrity and permissions (0600). Only after a separate administrative decision and with PackSphere stopped, configure the application to use the restored file. Never perform an unverified in-place overwrite.

The command refuses existing destinations and unsupported PostgreSQL dump formats. It uses an atomic hard-link installation from a temporary file and synchronizes the containing directory. No source or destination database is deleted.

PostgreSQL recovery requires a separate `pg_restore` plan on a new database, migration compatibility review and independently restored artifact storage. The PackSphere database backup contains database state only.
