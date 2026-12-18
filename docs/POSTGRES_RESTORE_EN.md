# Offline PostgreSQL backup restore (r64)

Requires PostgreSQL pg_restore in the restore environment and a pre-created **empty** target database, separate from the source. The tool verifies the backup catalog metadata, SHA-256 and the pg_restore table of contents, rejects nonempty target databases, and runs pg_restore with --single-transaction, --exit-on-error, --no-owner and --no-privileges. This is a **database-only** restore; it does NOT restore OCI blobs, generic artifacts, credentials, or storage volumes. Stop all writers and test the restore on a nonproduction destination.

```bash
packsphere-backup-restore 12 --postgres-target-url 'postgresql://restore_user@db-host/recovery_database'
```

Never supply the live database as target. Use restricted credentials and avoid putting passwords in shell history. Do not deploy restored DB to production without checking external artifact storage consistency.
