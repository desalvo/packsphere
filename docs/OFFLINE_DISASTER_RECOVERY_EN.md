# Offline database and artifact recovery bundle

Stop all application/API/worker publishers and ensure there are no writes before capture. Export the database using a consistent SQLite backup or `pg_dump -Fc`; then create one recovery archive with that database dump and the POSIX artifact tree. The CLI requires `--quiesced`, which is an operator acknowledgement, not a technical write lock. It is unsafe to run online without an enforced maintenance window.

```bash
packsphere-offline-bundle create /secure/backups/db.dump /srv/packsphere/storage /secure/backups/recovery.tar --quiesced
packsphere-offline-bundle verify /secure/backups/recovery.tar
packsphere-offline-bundle restore /secure/backups/recovery.tar /srv/packsphere/recovery-new
```

The bundle contains hashes for the database and artifact archive and checks all individual artifacts. Restore creates a new staging directory; it does not import PostgreSQL. Restore the staged `.dump` into a separate empty database using the documented `pg_restore` procedure; check users, Secrets and deployment configuration separately. The S3 backend is not included. Never overwrite the live installation.
