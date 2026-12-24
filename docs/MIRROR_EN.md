# Scheduled remote repository mirroring

PackSphere provides `packsphere-mirror`, a standalone scheduled service for read-only ingest of remote repository files into immutable local POSIX snapshots. This initial integration supports HTTP/HTTPS manifest sources, WebDAV/WebDAVS recursive listings, FTP/FTPS (MLSD), S3-compatible object stores (including Ceph RGW), and rsync/SCP transports. This is **file-level mirroring**: it does not re-sign APT/RPM metadata, import OCI manifests into the native registry, or guarantee an atomic snapshot at the upstream server. Use a quiesced upstream or release-specific prefix for consistency.

Create a protected configuration file, e.g. `/etc/packsphere/mirrors.json`, owned by the service administrator. Mount credentials as separate files with `0600` permissions. Do not embed credentials in URLs or command arguments. For S3, use IAM/instance credentials or configured boto3 environment variables.

```json
{
  "mirrors": [
    {"name": "vendor-apt", "protocol": "https", "url": "https://vendor.example/repo/", "interval_seconds": 21600, "max_bytes": 5368709120},
    {"name": "upstream-webdav", "protocol": "webdavs", "url": "https://dav.example/repo/", "interval_seconds": 86400},
    {"name": "archive-rgw", "protocol": "s3", "bucket": "repo", "prefix": "stable", "endpoint_url": "https://rgw.example", "interval_seconds": 86400}
  ]
}
```

HTTP/HTTPS expects `mirror-index.json` at the configured URL containing `{"files":[{"path":"dists/stable/Release","sha256":"<64 lowercase hex characters>"}]}`. Files are downloaded relative to the URL and checked against provided SHA-256 digests. WebDAV uses PROPFIND Depth: infinity; a server may reject that request, in which case use manifest HTTP or rsync. FTP mirrors need MLSD support. FTPS verifies the server certificate and encrypts the data channel. Plain FTP is limited to anonymous public mirrors. For authenticated downloads use FTPS or HTTPS. HTTP bearer tokens require HTTPS and a direct download URL without redirects. Public HTTP redirects must stay within the same repository and origin. For SSH transports configure non-interactive host-key verification and SSH keys outside the JSON; rsync and scp binaries must be installed. The service does not invoke a shell.

Run `packsphere-mirror --config /etc/packsphere/mirrors.json --root /var/lib/packsphere/mirrors --once --dry-run`, then repeat without `--dry-run` to publish snapshots. `--mirror NAME` limits execution to one configured source. Without `--once` the worker checks source intervals each minute. Each run stages a full snapshot, validates paths and optional checksums, then publishes an immutable `snapshot-<id>` directory and atomically updates `CURRENT`. Previous snapshots are left available for rollback. Snapshot retention/garbage collection is not yet automatic. The administrator must monitor disk free space and prune snapshots only after confirming they are not referenced.

The mirror destinations are **not** automatically exposed as PackSphere APT/RPM, OCI or generic tenant repositories; the administrative publishing/alias step is still pending. Mirroring to POSIX storage and local Compose deployments is supported; distributed scheduler leadership, multi-pod fencing, secret rotation and full authorization UI are future work. Remote URLs can reach internal hosts: give configuration write access only to trusted administrators and apply egress restrictions to the worker.

### Durable scheduling, snapshots and status (r73)

Successful mirror runs persist a `state.json` record in the mirror's private directory. An interrupted or failed run does not advance `last_success`; the scheduler thus retries on the next scan after restart, rather than treating the failed attempt as success. Use `packsphere-mirror --config /etc/packsphere/mirrors.json --root /var/lib/packsphere/mirrors --status` to inspect the last success without accessing upstream servers.

Set `retain_snapshots` on each mirror (integer 1–1000; default **3**) to remove older completed snapshots after publication. The CURRENT snapshot is always preserved. Dry runs create neither a new CURRENT nor a persisted success record. Retention applies only to completed snapshots; maintenance of abandoned staging directories and multi-node orchestration remain separate work.

Example mirror entry: `{"name":"vendor","protocol":"https","url":"https://example.org/repository/","interval_seconds":3600,"retain_snapshots":3}`.

## Administrator dashboard integration (r74)

Administrators can now list the configured mirrors and their last persisted status, replace definitions using the JSON editor, and manually trigger a dry-run or actual sync from the Administration > Repository mirrors panel. The corresponding admin-only endpoints are `GET /api/admin/mirrors`, `PUT /api/admin/mirrors`, and `POST /api/admin/mirrors/{name}/run?dry_run=true|false`. Definitions are stored with mode 0600 under the configured POSIX storage root in `mirrors/admin-mirrors.json`; they are not automatically synchronized with the independent `packsphere-mirror --config` worker configuration. To use the same definitions in the scheduler, explicitly point its `--config` at that file and mount the same root in the worker. In a multi-pod configuration, HTTP-triggered mirroring and scheduler execution require a shared POSIX volume and working cross-node advisory locking. Do not enter secrets directly in JSON; use protected credential-file references. The API run is synchronous from a job semantics perspective and can take a long time; durable job-queue integration remains future work.

## Administrative background jobs (r75)

The administrator **Run** and **Preview** actions now enqueue a `mirror` job in the shared database queue, returning HTTP 202 and a job ID instead of holding a web request open. Start `packsphere-queue` as a separate worker process; the worker reads the administrator-managed definitions from `<storage_root>/mirrors/admin-mirrors.json` and publishes snapshots with the existing atomic mirror mechanism. Admins can view the latest mirror job states, attempt counts and sanitized errors in **Mirror job history** or via `GET /api/admin/mirrors/jobs?limit=20`. Use `POST /api/admin/mirrors/jobs/{id}/retry` to queue a **new** attempt after a failed job (never retry a running or completed job). The existing lease recovery mechanism requeues abandoned running jobs; publication uses per-mirror filesystem locks. Retry attempts do not overwrite completed snapshots. This is not yet an indexed, complete history across more than 500 candidate jobs, and does not yet expose per-file progress or downloadable execution logs. Separate instances must share the configured storage path and database.

### r79 authenticated tenant mirror access
Set `tenant_slug` on an administrator-controlled mirror definition to bind its immutable CURRENT snapshot to that tenant. Tenant members and global administrators may list `GET /api/tenants/{slug}/mirrors`, inspect SHA-256 inventory via `GET /api/tenants/{slug}/mirrors/{mirror_name}/files`, and download authenticated read-only files via `GET /api/tenants/{slug}/mirrors/{mirror_name}/download/{file_path}`. A complete checksum inventory is checked before reading; this is intentionally more costly than regular static serving. Mirror snapshots do not become anonymously accessible APT/RPM package indexes or an OCI registry automatically. The queue worker renews its lease before publishing but this is not a certified cross-node storage fencing primitive.

## Verified incremental HTTP mirroring (r82)
An unchanged file with a source SHA-256 is copied from an existing fully verified local snapshot rather than downloaded. Reused files are checked again while copying; unsigned entries are downloaded normally. The download budget applies to remote transferred bytes; the mirror still requires adequate free local storage. An expired job lease is checked again at the final publication barrier.


r88: Rejected publications discard only newly staged, unpublished snapshots. Published snapshots are retained for recovery if database commit fails.

### r108: transaction-scoped publication serialization

In PostgreSQL deployments, mirror publication obtains a resource-specific
`pg_advisory_xact_lock` **before** validating the job lease. Independent jobs
publishing the same mirror therefore cannot enter the database-protected
publication critical section concurrently. The lock releases automatically on
transaction completion or connection loss; the durable publication intent and
offline reconciliation remain mandatory after uncertain writes. This mechanism
provides cooperative serialization, **not physical fencing** of an isolated
CephFS/NFS writer. Do not claim multi-node split-brain certification from
unit tests; exercise lost connectivity, failover and actual storage mounts.

## r109: stale-generation protection

Before a mirror's CURRENT pointer is exchanged, the publisher validates the exact
CURRENT and state.json generation again **inside** its PostgreSQL per-mirror
transaction lock. A concurrent publication, or a newly observed publication
intent, aborts the attempt without replacing CURRENT. Operators must investigate
uncertain intents offline. This protects cooperative PostgreSQL publishers; it
does not constitute physical fencing of isolated filesystem clients.
