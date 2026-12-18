# Database backups, replication and disaster recovery

PackSphere 0.1.0-r22 provides database-only consistent backups. PostgreSQL uses `pg_dump -Fc` (database custom format); SQLite uses its online backup API. Backups include PackSphere SQL metadata (users, tenant membership, accounting, repository metadata stored in SQL), **not** the external blobs, OCI registry filesystem, repository generation files, signing keys, Secrets, or database WAL archives. Back those up independently. This is not yet automatic HA or point-in-time recovery.

## Storage and operations

For local, NFS or CephFS deployments, backups default to `<storage_root>/backup`; change using `PACKSPHERE_BACKUP_PATH`. For S3/Ceph RGW, copies use the configured bucket and `PACKSPHERE_BACKUP_PREFIX` (default `backup`). Set `PACKSPHERE_BACKUP_RETENTION_DAYS` (default 30). Files are hashed with SHA-256, verified at download, and recorded in SQL. Keep the database and artifact backups on independent failure domains and restrict bucket/mount permissions. Use encrypted storage, TLS and off-site copies.

Admin UI lists backups, creates them, downloads, deletes and triggers retention cleanup. REST: `POST /api/admin/backups`, `GET /api/admin/backups`, `GET /api/admin/backups/{id}/download`, `DELETE /api/admin/backups/{id}`, `POST /api/admin/backups/cleanup?dry_run=true|false`. These routes require a platform administrator session.

## Scheduling

In Kubernetes, modify `deploy/kubernetes.yaml` CronJob schedule (default 02:00 daily), enable `PACKSPHERE_BACKUP_ENABLED=true` in `packsphere-env` and ensure PVC is shared. In Docker Compose, trigger `docker compose --profile backup run --rm backup` from host cron/systemd timer. A one-shot runner is `packsphere-backup --once`. Never run concurrent scheduled backup jobs on the same instance. Set permissions to allow writing to the target. Periodic backup schedule changes require updating the CronJob or system scheduler; the API currently shows settings but does not persist edits.

## Between PackSphere instances

Set `PACKSPHERE_BACKUP_PEER_URLS='["https://secondary.example"]'` and the same independently protected `PACKSPHERE_BACKUP_PEER_TOKEN` (at least 32 characters) on both sender and receiving peer. Scheduled worker copies each backup using an authenticated, checksum-verified HTTPS PUT. The receiving peer stores a cataloged replica, idempotently. This is **asynchronous backup replication**, not database streaming replication or active-active HA. The API is disabled when the token is unset. Secure peers by network policy / firewall, rotate secrets, and verify restoration regularly.

## Restore rehearsal

1. Put the target PackSphere instance in maintenance mode and stop writers and background workers.
2. Download and SHA-256 verify a known-good backup, and separately recover external artifact storage, repository generations, OCI blob data, signing keys and configuration at a compatible point in time.
3. Restore PostgreSQL into a freshly created database using `pg_restore --clean --if-exists` with carefully reviewed target options, or replace SQLite only while the application is stopped. Use a disposable recovery environment first.
4. Validate schema compatibility, tenant permissions, repository and OCI pointers, billing ledger, downloads and rollback before switching traffic.
5. Resume workers only after validation. For primary failure, switch DNS/Ingress manually and ensure former primary is fenced. Automated promotion, WAL shipping, database synchronous replication, RPO/RTO guarantees and split-brain prevention are **not** implemented.

A backup can only be considered restorable when a full system recovery rehearsal, including non-database assets, succeeds.

### r106 mirror publication recovery gate
A writer will now refuse to start another mirror publication if a prior `CURRENT`
pointer lacks matching, verified `state.json` metadata. An interrupted
post-swap database validation therefore leaves the mirror blocked, rather than
allowing the next worker to advance the pointer automatically. Stop all mirror
writers, inspect the queue lease history and run the offline
`packsphere-mirror-reconcile` verification; state reconciliation explicitly
requires `--writers-stopped`. This is cooperative fail-closed recovery, **not**
physical fencing on CephFS/NFS. Directory fsync of CURRENT now precedes the
post-swap PostgreSQL barrier validation. Real multi-host isolation tests remain.

### r112: S3 bucket configuration safety artifact

`packsphere.s3_bucket_configuration.capture(client, bucket, output_path)` exports bucket policy, versioning, lifecycle, server-side encryption, public-access block and ownership controls to an exclusive mode-0600 SHA-256 checked JSON artifact. Reads fail closed on unsupported APIs instead of silently inventing defaults. `verify(path)` checks structure and checksum; `restore(client, bucket, path)` is a read-only preview unless `apply=True`. The implementation intentionally refuses automatic restores if any setting was absent, or if the target is already configured. Explicit restore is not atomic and must be followed by independent provider-side verification. ACLs, bucket notifications, replication, IAM policies outside the bucket, object locks and complete coordinated installation recovery are NOT covered. Always quiesce writers for coordinated captures.
