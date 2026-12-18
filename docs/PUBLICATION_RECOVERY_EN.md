# Scheduled publication recovery (POSIX)

Use `packsphere-publication-scheduler --once` to preview stale journal entries, or `--once --apply-verified` to commit **only** already-published artifacts whose existing storage and metadata pass strict verification. The scheduler never creates or deletes blobs and never repairs missing metadata. Unresolved records yield exit code 2 in single-pass mode for monitoring.

Configure `--age-seconds` (minimum 60, default 3600), `--limit` (1–10000), `--tenant-id`, `--oci-only` or `--generic-only`, and `--interval-hours` (1–720). Both generic and OCI workflows are covered, sharing a bounded scan budget. Unresolved entries remain available for manual inspection.

Docker Compose includes a recovery service for POSIX deployments. Kubernetes includes an **optional** CronJob manifest, requiring the correct shared PVC name, database secret, suitable RBAC, and deployment-specific settings. Do not enable for S3. Never run overlapping manually triggered recovery jobs against non-shared storage. Test preview mode and database access first.

**Fair scan allocation (r62):** When both generic and OCI recovery are enabled, each receives a bounded part of the global scan budget. For odd limits the extra slot alternates by UTC day. Use `--generic-only` or `--oci-only` to give the full budget to one family. With a limit of one, a family is served on alternating days. This prevents unbounded starvation at the category level, but not across tenants; operational tests on shared databases are still required.

Post-swap lease or database failures in r105 must be treated as uncertain publications requiring reconciliation, without destructive automatic rollback.

## r110: state finalization inside the lease barrier

The `CURRENT` pointer and `state.json` are both durably written while the
PostgreSQL publication barrier is held. The barrier validates job ownership
again after both writes. If that validation fails, `.publication-intent.json`
is retained and offline reconciliation is required; no automatic rollback of
visible bytes occurs. This does not constitute physical fencing of an isolated
CephFS/NFS writer and must not be represented as such.
