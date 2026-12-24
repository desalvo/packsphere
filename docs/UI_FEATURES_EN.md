# PackSphere operator console

[Italiano](UI_FEATURES_IT.md)

Open the server root, sign in and choose a workspace. The selector and sign-in token use tab session storage. **Sign out** clears the local session. **My account → Sign out on all devices** revokes sessions on the server. Copy each generated credential before closing its dialog. Use HTTPS outside isolated local tests.

The language control is available before and after sign-in. It persists EN or IT in browser storage. The UI follows the device color scheme and collapses navigation into **Menu** on small screens. Page titles, controls, status messages, confirmation prompts, dates, numbers and errors follow the selected language. Protocol names, server identifiers, raw JSON reports, audit evidence and exported files retain their original values. Browser-native dialogs follow the browser locale.

## GUI, API and CLI coverage

In this table, `T` means `/api/tenants/{slug}` and `A` means `/api/admin`. The last column identifies related operator tools. Use the GUI or authenticated API for rows with no dedicated CLI.

| Console page | Available operations | API families | Related CLI or client |
| --- | --- | --- | --- |
| Overview | Create or select workspace, inspect usage breakdown, quota, reservations and recent uploads | `/api/tenants`, `T/usage`, `T/events`, `T/reservations/stats` | `packsphere-usage-reconcile` |
| Files | Upload with progress, search, download, check SHA-256, replace, trash, restore, preview retention or purge, browse shared mirrors | `T/artifacts`, `/files`, `T/trash`, `T/retention`, `T/mirrors` | `packsphere-reconcile` |
| Repositories | Select public DEB or RPM packages, specify project, format, channel, distribution and optional GPG fingerprint, publish, inspect generations, roll back | `T/publish`, `T/repositories/…/generations`, `…/rollback` | `packsphere-publication-recovery` |
| OCI registry | Browse repositories, tags and manifests, change visibility, inspect integrity or upload sessions, remove references, preview and confirm blob or session cleanup, queue configured replicas | `/api/oci/{slug}`, `A/oci-replicas` | Registry client for push and pull, `packsphere-oci-maintenance` |
| Members & quotas | Add, change or remove roles, edit workspace quota, reserve bytes, commit or cancel reservations, retire empty workspaces | `T/members`, `T/quota`, `T/reservations`, `T/retire` | `packsphere-reservations` |
| Credentials | Issue and revoke scoped CI or personal read-only WebDAV and SFTP tokens | `T/credentials`, `/api/me/dav-tokens` | WebDAV and SFTP clients |
| Accounting | Estimate charges, preview a UTC period, save, review or void drafts, register individual or batch receipt references, inspect settlement, reconciliation and ledger, export CSV and JSON | `/api/billing/plans`, `T/billing`, `T/ledger` | `packsphere-receipt-bundle` |
| Accounting → Subscription sandbox (admin) | Create fixed-price test subscriptions, simulate a renewal, failed payment, cancellation, refund or invoice decision, inspect events and reconciliation | `A/sandbox/{slug}`, `…/subscriptions`, `…/simulate`, `…/invoice` | — |
| My account | Change password, revoke sessions | `/api/me` | — |
| Users & limits | Create, disable, enable or permanently retire users, revoke sessions, edit quotas and server limits | `/api/users`, `A/users`, `A/settings/limits` | — |
| Health & jobs | Check readiness, disk, outbox, alerts and queue, retry failed or cancel queued jobs, clear expired reservations | `/healthz`, `/readyz`, `A/metrics`, `A/jobs`, `A/reservations` | `packsphere-queue` |
| Mirrors | Replace JSON definitions, preview and queue runs, inspect job progress, download authenticated reports, retry failures | `A/mirrors` | `packsphere-mirror`, `packsphere-mirror-audit` |
| Backup & recovery | View settings and readiness, create or queue a database backup, verify checksum and size, download, delete, apply retention | `A/backups`, `A/jobs/backup` | `packsphere-backup-restore`, `packsphere-recovery-run`, `packsphere-post-restore-smoke` |
| Audit log | Filter, page, summarize and export records, review unconfirmed events against evidence, configure retention, preview and apply purge | `A/audit` | `packsphere-audit` |

Readers can browse workspace data. Publishers and maintainers have write controls. Owners also manage members and file lifecycle. Administrators manage the service, workspace quotas, retirement and replicas. The server validates every request. Refresh after an external role change or stale-file conflict. File replacement and deletion check the previous SHA-256. Destructive actions ask for confirmation. Review preview counts before confirming cleanup.

Accounting is a non-fiscal simulation. It creates no invoices or payments. In **Accounting → Subscription sandbox**, choose Starter (€10) or Team (€49) for the selected workspace. Only simulated events are available. The console collects no customer or payment details. The event menu follows the current state. A renewal opens another cycle with a pending invoice. A refund returns the last period's simulated amount and closes the subscription. Download **Non-fiscal JSON** for the last cycle of any test subscription. Expand **Simulated events** to inspect the history and check reconciliation above the plan selector.

Use the server's workers for queued jobs. Use **Refresh** to check progress. Database verification covers the backup file only. Perform actual restoration in an isolated environment, verify the artifact store separately and run the recovery smoke checks before cutover.

## Browser verification

Run from the checkout with Python 3.11+ in an isolated environment.

```sh
python -m pip install -e '.[dev]' playwright
python -m playwright install chromium --only-shell
python -m pytest -q tests/browser_dashboard.py tests/browser_mirror_report.py
```

Set `PACKSPHERE_TEST_CHROMIUM` to an existing Chromium executable if needed. Install `apt-utils` and set `PACKSPHERE_TEST_DEB` to the path of a valid disposable DEB to include APT publication and rollback. The tests create temporary SQLite databases, local storage, random credentials and loopback HTTP listeners. They exercise the browser UI with real responses and verify authenticated downloads, language persistence, roles, simulated subscriptions and mobile navigation. They do not contact production mirrors, run a remote registry transfer or restore a production database.
