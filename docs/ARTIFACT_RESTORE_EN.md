# Offline POSIX Artifact Backup and Restore

This is a standalone, verifiable artifact snapshot, NOT a database-consistent disaster-recovery bundle. Quiesce all writes before creating it; independently capture the PostgreSQL/SQLite database and record a common recovery point. Works on POSIX filesystems and rejects symlinks and hard links. It does not support S3 objects.

```bash
packsphere-artifact-snapshot create /srv/packsphere/storage /secure/backups/artifacts.tar
packsphere-artifact-snapshot verify /secure/backups/artifacts.tar
packsphere-artifact-snapshot restore /secure/backups/artifacts.tar /srv/packsphere/restore-new
```

Every file has a SHA-256 entry in MANIFEST.json; all contents are verified before a restore is accepted. Restore requires a nonexistent destination and never overwrites existing data. Retain archives offsite and restrict access because they may contain private tenant artifacts. Do not treat this as PostgreSQL or S3 recovery.
