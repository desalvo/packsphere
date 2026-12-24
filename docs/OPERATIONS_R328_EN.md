# PackSphere 0.1.0 r328

## Upgrade

Stop all writers before upgrading r327. Verify backups of the database, data directory and object storage. Verify the database selected by PACKSPHERE_DATABASE_URL. Run python scripts/migrate_postgres.py to inspect the plan. Add --apply after reviewing it. Migration 0014 records account state and 0015 adds artifact trash and retired tenants. Keep the API and workers on the same revision. SQLite is intended for standalone use. Retain the source database for rollback.

## Accounts, roles and quotas

Administrators can deactivate, reactivate and remove users. Before disabling an owner, add another active owner. The service transfers ownership within the same transaction. Permanent removal replaces the username with a random identifier and retains historical accounting links. A durable generation invalidates user and OCI sessions. Logout invalidates all personal sessions. Changing the password or disabling the account also revokes service and mount credentials. Changing a role revokes the affected tenant's keys and mount tokens covering it. Set quota to null for unlimited use. Zero prevents additional usage.

## Files and registries

Read the SHA-256 digest of a file and supply it as If-Match before replacement or deletion. If it has changed, reload the file before deciding. Trash retains content for 30 days. Preview retention and cleanup with dry_run before applying. Tenant retirement requires confirmation of its name and a check for conflicting content. Removing an OCI tag retains the immutable manifest. To reclaim space inspect dependencies, explicitly delete the manifest by digest and preview collection of orphan blobs after the grace period. Generic files may reside in S3. Registries and repositories use a shared POSIX filesystem.

## Read-only access

Issue a personal credential scoped to the required tenants and projects. The WebDAV path /dav/tenant/oci/project exposes tags, manifests and blobs. For SFTP select protocol=sftp. Use the account username and the pssftp_ credential shown once as the password. WebDAV and SFTP tokens are distinct. Project filters cover repository and OCI trees. Generic files share the tenant scope.

Install the sftp extra for the gateway. Provide a persistent private SSH host key with mode 0600. Run packsphere-sftp --host-key /path/host_ed25519 under a service account configured like the API. Defaults are 127.0.0.1 and port 2222. Confirm the host fingerprint through an independent channel. The service offers no shell, port forwarding or file writes.

## Operations and recovery

GET /api/admin/metrics shows queue state, pending notifications, disk space, backups and unmatched audit intents. GET /metrics supplies authenticated monitoring counters. Review evidence before recording a decision on an intent. Backup verification compares size and digest. Also perform a full restore to an isolated target.

Direct backups, publication, rollback and backup verification share the global queue capacity. Saturation returns HTTP 429. Administrators may cancel queued jobs only. Direct operations renew their lease every 15 minutes. An expired one-hour lease requires operator review. Configure the same PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE for all PostgreSQL writers and the capture process. External controls must block clients that write directly to storage.

## Commercial sandbox

Migration 0016 keeps all simulated events separate from customer usage and administrative billing. As administrator open Billing, select a test tenant and start a Starter or Team subscription. Test renewal failure and retry, invoice rejection and acceptance, cancellation and a refund of the most recent paid cycle. Review the event order and reconciliation result. Reusing an identical request identifier prevents duplicates. A conflicting retry or an out-of-order callback returns HTTP 409.

The built-in provider runs locally, uses fixed EUR amounts and accepts no payment details. Inbound callbacks are disabled by default. For an isolated integration test set a dedicated random PACKSPHERE_SANDBOX_WEBHOOK_SECRET of at least 32 bytes, never a production key. See docs/COMMERCIAL_SANDBOX.md for the signed event contract. The sandbox cannot collect funds, send invoices to tax authorities or change tenant access. Every document is marked NON_FISCAL.
