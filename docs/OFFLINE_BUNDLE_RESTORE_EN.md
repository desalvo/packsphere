# Offline PostgreSQL and POSIX restore

Stop all PackSphere writers before creating the bundle. Verify the archive before restoring. Create a **separate empty PostgreSQL database** on the target server and provision database credentials with suitable ownership privileges.

```bash
packsphere-offline-bundle verify /secure/backups/recovery.tar
packsphere-offline-bundle restore /secure/backups/recovery.tar /srv/packsphere/restore-new \
  --postgres-source-url 'postgresql://source_user@source-host/packsphere' \
  --postgres-target-url 'postgresql://restore_user@restore-host/packsphere_recovery'
```

The command verifies both components, restores the artifacts to a new directory, checks that the database is empty, inspects the PostgreSQL dump using `pg_restore --list`, rechecks emptiness, and imports via `pg_restore --single-transaction --exit-on-error`. Existing databases and artifact directories are never intentionally overwritten. If import fails, staged artifacts and dump remain for investigation. This operation does not restore deployment secrets, external configuration, or S3 objects, and requires an operator-controlled cutover after validation. Test using a real PostgreSQL instance before production use.
