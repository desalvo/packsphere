# PackSphere 0.1.0 · Stable build r333

## First stable release · 25 December 2026

[Download v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) · [Checksums](docs/validation/r333/release/SHA256SUMS) · [Proxmox setup](packaging/proxmox/README.md) · [Verified assets](docs/validation/r333/release/published.json)

Use `docker pull ghcr.io/desalvo/packsphere:0.1.0` for Linux amd64 or arm64. For Proxmox VE, select the Debian 13 amd64 CT template. Native Ubuntu 24.04 and Debian 13 use distinct DEBs. One RPM supports Rocky Linux 9 and 10 with Python 3.12. All [17 release jobs](https://github.com/desalvo/packsphere/actions/runs/51802762004) passed on the tagged commit.

**Stable build · 100% · 194/194.** All 13 jobs passed on [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). [Verified results, audits and package checksums](docs/validation/r333/RESULTS.md). Deployment is a separate operation.

Prepare and verify this build with [release notes](docs/RELEASE_0.1.0.md) and [manuals](docs/MANUALS.md). Check the release page for distribution status. Check the matching qualification artifact for all 65 objectives, coverage, VM failover, fencing and package digests. The free default, simulated Stripe tests and local XML scope remain unchanged.

## Revision history

# PackSphere 0.1.0-r332 · RC

**Product v2 · 100% · 194/194.** All 13 jobs passed on [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Verified results and package checksums](docs/validation/r332/RESULTS.md). Multi-node VM trials and offline commercial checks satisfy the agreed criteria. No production authorization.

[Product profile v2](docs/PRODUCT_COMPLETION_V2.json) keeps all 65 objectives and 194 points. Qualification requires multi-node VM failover and fencing, a free default, simulated Stripe flows without provider credentials and offline validation of both FatturaPA profiles. Check the matching CI run and its qualification.json before selecting a package. [Operator notes](docs/OPERATIONS_R332_EN.md) · [Acceptance](docs/PRODUCT_STATUS_R332.md)

# PackSphere 0.1.0-r331 · RC

The [r331 qualification](docs/validation/r331/RESULTS.md) passed on [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451). The release candidate covers 65 objectives within the documented server profile. Paid plans start disabled. S3 registry storage and Stripe test checkout are opt-in. XML export is offline. The original global estimate is 95.2%. Check the source commit and SHA-256 of each package before installation. See the [operations guide](docs/OPERATIONS_R331_EN.md) and [scope](docs/PRODUCT_STATUS_R331.md).

Free by default. Optional Stripe test checkout, offline FatturaPA XML and S3-backed package repositories and OCI require explicit configuration or operator action. [Operations](docs/OPERATIONS_R331_EN.md) · [Scope](docs/PRODUCT_STATUS_R331.md) · [Manuals](docs/MANUALS.md). Require RC qualification on the selected commit. Earlier sections refer to their respective releases.

## PackSphere 0.1.0-r330 · RC

The [r330 qualification](docs/validation/r330/RESULTS.md) passed on [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372). The release candidate covers 65 objectives within the documented server profile. It uses virtual HA, hybrid storage and a commercial sandbox. The original global estimate is 91.6%. Check the source commit and SHA-256 of each package before installation. See the [operations guide](docs/OPERATIONS_R330_EN.md) and [scope](docs/PRODUCT_STATUS_R330.md).

## PackSphere 0.1.0-r329 · RC

All 13 jobs passed on [ca95f7c](https://github.com/desalvo/packsphere/actions/runs/51614273500) including RC qualification. 1758 general tests passed at 79.36% coverage. The 13 environment-specific cases ran in the dedicated jobs. The three Gitleaks scans returned no matches. [RC evidence](docs/validation/r329/RESULTS.md)

The rc channel now requires [RC qualification](docs/RC.md) on the exact commit. Check the CI job and package digests before installation. Virtual HA and simulated commerce remain the agreed scope. See the [upgrade notes](docs/OPERATIONS_R329_EN.md).

Product estimate 85.7%. 166.3 of 194 planning points for the unchanged global v1 scope. B09–B13 meet the application accounting criteria. Historical physical HA and commercial extensions remain in v1. The release decision is separate and requires the current CI run.

## PackSphere 0.1.0-r328 · 24 December 2026

**Early channel.** r328 adds file and OCI lifecycle, authenticated streaming replication, SFTP and DAV virtual access, user and credential revocation, shared job admission, audit, capture guards, HA templates, bilingual administration and an isolated subscription and invoice simulator.

Review [upgrade steps](docs/OPERATIONS_R328_EN.md), [console workflows](docs/UI_FEATURES_EN.md), [storage rules](docs/FILE_LIFECYCLE.md), [registry support](docs/OCI_LIFECYCLE.md), [sandbox contract](docs/COMMERCIAL_SANDBOX.md) and [validation](docs/validation/r328/RESULTS.md). Before upgrading r327, stop writers and verify the backup. Set PACKSPHERE_DATABASE_URL. Review `python scripts/migrate_postgres.py` and add `--apply` to install migrations 0014–0016. Check that the plan is empty before restarting all services at the same revision.

The commercial lab uses simulated EUR amounts and NON_FISCAL documents only. No live payments, outgoing callbacks or fiscal submission. S3 covers generic files and backups. OCI and repositories require POSIX. The [virtual HA lab](tests/lab/virtual/README.md) satisfies the HA criteria for both RC and production. Physical host and power tests are optional. See the [site recovery drill](docs/SITE_RECOVERY.md), [OCI checks](docs/OCI_LIFECYCLE.md) and [native upgrade matrix](docs/NATIVE_UPGRADES.md) for the scope of the isolated CI labs. [All three checks passed on `049eb45`](docs/validation/r328/RESULTS.md). Earlier entries below preserve prior checkpoints.

## PackSphere 0.1.0-r327 · 24 December 2026

**Early channel.** Review [upgrade and readiness](docs/OPERATIONS_R327_EN.md), [quota attribution](docs/QUOTA_ACCOUNTING_EN.md), [metering and recovery](docs/METERING.md) and [validation evidence](docs/validation/r327/RESULTS.md). Use a verified database backup and stop writers before the PostgreSQL r326 upgrade. With PACKSPHERE_DATABASE_URL set, run `python scripts/migrate_postgres.py` to preview and add `--apply` to apply migrations 0011–0013 together. Check the plan again before restarting. The default storage sampler remains approximate. Integrated byte-hours require opt-in.

**Compatibility.** Plain FTP is limited to anonymous access. Use FTPS or HTTPS for credentials. Grant HeadBucket for S3 readiness. Kubernetes admission uses /readyz and process liveness uses /healthz.

**Validation boundary.** Single-host PostgreSQL promotion and a full application read after PostgreSQL, S3 and POSIX restore were exercised locally. Independent failure domains, physical fencing and target-platform installation still require verification. Earlier sections below are historical.

## r325 — Managed hourly storage accounting

Restart-safe paginated current-hour sampler, ledger/outbox replay validation,
graceful worker lifecycle, dry run and opt-in Compose/Kubernetes/systemd deployment.
42 local targeted tests passed. Approximate observations, not exact temporal billing.
Product estimate 44.2%; RC/HA/DR and global Ruff remain open. Base archive r323;
mentioned r324 unavailable, no unverified merge claimed.

## r301 — Aggiornamento documentale dello stato di sviluppo (22 ottobre 2026)

Inclusi inventario C01-C24, backlog B01-B41, audit completo e verifica integrale.
Vedere docs/DEVELOPMENT_STATUS.md. Nessun cambiamento al codice o alla revisione.

## r301 - Authenticated offline recovery benchmarks

- New run/verify/history CLI with monotonic timing and explicit local rehearsal budgets.
- Mandatory authenticated source set and HMAC report verification; private atomic no-replace publication.
- Same-bundle history with duplicate-run rejection, median/worst/best duration and budget failures.
- Local signed-bundle staging tested end to end; production PostgreSQL/S3/HA and RTO/RPO remain unverified.
- IT/EN operational instructions, source-driven PDF manuals and development status updated.

## 0.1.0-r300 — Recovery PostgreSQL coerente con il deployment

- I controlli live e l'inventario di recovery accettano `postgresql+psycopg://`, come Compose; gli URL `postgresql://` selezionano il driver psycopg 3 incluso nelle dipendenze. Gli URL espliciti psycopg2 restano supportati se il driver è installato separatamente.
- Gli inventari legacy malformati sono rifiutati con ValueError prima di aprire connessioni. Le prove v1 incomplete restano vietate.
- Corretto il fixture legacy r245 affinché contenga tutte le quattro tabelle obbligatorie; aggiunta verifica esplicita del rifiuto di prove firmate ma troncate.
- Archivi amministrativi: rifiuto di NaN/Infinity, tenant booleani e conteggi pagina booleani/negativi prima della lettura delle pagine.
- Manuali PDF IT/EN rigenerati per r300.
- Nessuna modifica alle configurazioni di servizi reali; manifest di esempio aggiornati a r300. Nessun commit/push/tag/release eseguito.

PackSphere 0.1.0-r271: backup deletion now records an atomic database audit event; filesystem removal remains nontransactional.

## r269
- Administrative job retry now locks the job row and commits retry state with its audit record; resets previous lease identity and execution timestamps.
- HA multi-node, distributed DR, and full test suite remain unverified.

## r265 — Audit, distributed queue and DR fail-closed safeguards

- Audit sanitizes malformed IP metadata without blocking durable event recording.
- Queue claim rolls back transaction on any unexpected exception, including advisory-lock acquisition failures.
- DR rejects malformed remote S3 bucket-configuration verifier results.
- Three-area regression tests added. The major macroareas remain open pending end-to-end and infrastructure validation.

## r263 — DR regression alignment

Strict activation retains fail-closed independent-input preflight. Updated four legacy evidence tests to supply required HMAC key and added explicit no-I/O regression for missing authentication. Audit/DR global certification remains open.

## 0.1.0-r253 — Offline verification workflows

- OCI layout verifier: `python -m packsphere.oci_layout_verify /layouts --batch --max-layouts 100` verifies bounded direct child layouts and emits a per-layout JSON report (nonzero exit on failure).
- Receipt ledger: `python -m packsphere.receipt_ledger_verify_cli page-1.json page-2.json` verifies independently stored ledger pages, their continuity, watermark, tenant, digest and currency totals (does not certify bank payments).
- No deployment changes, migrations, or changes to running servers are required by these CLI additions.

## 0.1.0-r253 — OCI import credentials and receipt ledger integrity

Pinned OCI import credential reads reject hardlinks, invalid UTF-8 and concurrent modifications; administrative receipt verification rejects non-integer tenant identifiers even with regenerated digests. Regression tests added; no external provider, HA or disaster-recovery certification.

## r241 — Publication recovery worker lifecycle

The periodic POSIX/OCI publication reconciliation worker now drains safely on SIGTERM/SIGINT, waits interruptibly between sweeps, preserves one-shot exit semantics and restores signal handlers and database engine cleanup. Tested locally; external multi-node failover is not certified.


PackSphere 0.1.0-r241: production evidence admission file safety: pinned regular inode, hardlink/symlink rejection, mutation checks and strict JSON decoding.
## r241 — Independent PostgreSQL recovery readiness

Recovery readiness supports `--postgres-url`, `--expected-postgres-database` and `--require-live-postgres`. A read-only live check validates destination database identity, writable-primary status and core PackSphere schema tables; the gate rejects failures. This **does not prove restored row-level identity**, full transactional snapshot consistency, physical fencing, or atomic cross-storage cutover. Use only in isolated staging with writer quiescence.

## r233 — Outbox dead-letter remediation

Added `outbox_cli review --tenant ID [--limit 100] [--confirm]`. Without `--confirm`, no writes are performed. Confirmed replay locks selected PostgreSQL rows, checks ledger integrity, and changes all selected dead-letters atomically only when every selected event passes. External subscriber delivery still requires end-to-end infrastructure testing and consumer idempotency.

## r232 — Tenant-scoped outbox operations

- Tenant-scoped outbox statistics, read-only dead-letter inspection, and optional ledger-validated requeue with regression tests.

## r225 — Currency-safe receipt reconciliation

Manual non-fiscal receipt reconciliation now provides deterministic totals per currency; ambiguous cross-currency totals are null rather than silently added. The batch preview no longer requests a write row-lock; commit independently revalidates under a lock.  This does not verify bank payments or create fiscal invoices.

## r224 — OCI scheduled job configuration consistency

Scheduled OCI replica jobs now store a canonical SHA-256 of their validated definition. The worker rejects changed definitions before contacting a remote registry, preventing queued jobs from silently publishing to a changed destination. Manual jobs and older queued jobs without a digest retain backward compatibility.

### r224 — Secure OCI replica configuration loading
Replica job execution and periodic scheduling now share bounded (64 KiB), no-follow reads of replica definitions using pinned directory/file descriptors. Reject symlinks, hardlinks, non-private permissions, oversized files, and concurrent replacement/modification. Regression tests cover adversarial configuration files. This does not certify HA or multinode failover.


### r221 — OCI replica scheduling atomicity
PostgreSQL advisory-lock scheduling now explicitly rolls back the complete admission transaction on history reads, enqueue flush, or commit failures. This avoids retaining partial pending jobs and releases the transaction-scoped lock. Regression tests cover database errors, partial batches and successful admission. Real multinode failover still requires validation.


## r213 — authenticated administrative closeout
Optional HMAC-SHA256 authentication of non-fiscal billing closeouts; offline verification supports `--hmac-key-file` and `--require-authentication`. Key files must be private (mode 0600). This proves shared-key possession, not bank settlement or fiscal issuance.

**r207:** Recovery lock identity is rechecked after restore, detecting unlink/replacement; distributed HA and PostgreSQL/POSIX/S3 atomic cutover remain unverified.

### r206 — Recovery autenticato end-to-end

Propagazione della politica HMAC a verifica, staging e preflight S3; nuovi test di rifiuto prima delle scritture. Restano da certificare recovery distribuito, fencing multinodo, HA, audit globale, fatturazione fiscale, pagamenti e regressione integrale.

### r205 — Read-only staged recovery re-verification

Added `recovery_run --verify-only` to validate an existing recovery checkpoint and all staged content without modifying it, with optional `--verify-remote` to validate S3 destination against the attested set. Does not prove the independently imported PostgreSQL database state or physical distributed fencing.

### r204 — Capture directory and lock lifetime protection

Capture refuses completion when the destination directory is swapped and detects a replaced cooperative lock at release. Three new regression tests. Distributed fencing and cross-storage atomicity remain open.

### r203 — Capture lock and finalization marker race protection

Hardlink/replacement checks on cooperative capture locks and completion markers; regression tests added. Does not certify distributed recovery.



**r195:** Backup inventory now supports direct signing and full authenticated reconciliation. Distributed DR remains unverified.
r192: make PostgreSQL advisory-lock acquisition fail safe. A failed backend identification releases the acquired lock before returning the connection to its pool; if cleanup fails the connection is invalidated. Regression tests cover both branches. Physical storage fencing and real clustered validation remain open.

## r189 — HA lease clock authority

PostgreSQL `clock_timestamp()` is now the time authority for claiming, renewing, finishing and recovering worker leases. This avoids node-local clock skew as an input to lease decisions. Tests cover PostgreSQL clock selection, normalization and SQLite fallback. Physical fencing, real multinode failover and coordinated DR remain unverified.

## r188 — HA recovery consistency
Expired leases now correctly clear stale attempt lifecycle metadata and terminal failures record completion. This does not certify real multinode HA, physical fencing or full DR.

## 0.1.0-r186 (2026-10-15)

- HA queue: rejected lease renewals and completions now rollback the transaction, releasing any row lock immediately.
- Lease durations validated at admission and renewal: integral 1–86400 seconds.
- Regression tests cover rejected lease lock cleanup and invalid durations. Distributed split-brain and production HA are not certified.


## r184: Three operational workflows
1. Fleet-wide mirror audit is fail-closed and JSON-safe on invalid paths/limits (exit 3), without a partial report.
2. The database backup inventory supports `--hash-files` to produce SHA-256 entries with inode/mutation checks. This is a static catalog of locally readable files, not a transactional snapshot.
3. `backup_integrity ARCHIVE --catalog CATALOG.json` binds a backup to the catalog's recorded filename, size and hash, rejecting missing/duplicate entries and unsafe catalog files. Catalogs need external integrity protection; they are not signed.
Neither distributed fencing nor coordinated online DR nor multinode HA is certified.

## 0.1.0-r183 — Mirror fleet audit and local backup operations

Three bounded operational workflows: mirror-fleet audit now fails closed before scanning more than --max-mirrors entries; standalone backup_integrity verifies live archive bytes and expected SHA-256 with no-follow descriptors; backup_inventory lists only strictly named regular local backup archives, rejects symlinks and bounds work. These are locally testable operator workflows, not completion of physical fencing, consistent distributed backup, or HA.

## 0.1.0-r182 — Standalone offline OCI layout verification

Added a read-only operator/CI CLI for end-to-end validation of reachable OCI image-layout descriptors and content digests with machine-readable results and failure exit codes. This bounded offline validation workflow is complete at application level; registry interoperability, HA, physical fencing and full disaster recovery remain open.

## r181 — bounded OCI remote pull and atomic publication
The remote OCI pull now streams large blobs to private staging files while hashing; downloaded bytes are bounded, failed transfers are removed, and Linux renameat2 no-replace prevents publication over a concurrent destination. Remote registry integration testing remains outstanding.

## r180 — offline OCI import transport integrity
- OCI import validates and pins uploaded bytes; full end-to-end registry testing is still required. Distributed physical fencing and HA remain open.

## r179 — Public-key trust store preflight
Application-level keyring inspection available via CLI. Actual signing, client trust distribution, infrastructure HA/fencing and production certification remain open.


## 0.1.0-r175 — GitHub OIDC authorization scope
Exact policy-bound Github Actions CI exchange authorization is hardened and locally tested. This closes only the application-level OIDC claim authorization scope, not GitHub network interoperability, global audit, distributed fencing, DR or HA.


## 0.1.0-r174 — Offline signer rotation planning

The new `python -m packsphere.signer_rotation` CLI prepares a canonical signed-only overlapping-trust/retirement *plan*, verifies the plan digest and prints configuration variables for each deployment stage. The plan never contains private key material. Safe exclusive 0600 output and no-follow bounded input prevent accidental overwrites or unsafe file reads. Operators must distribute trust keys and perform client package-manager checks themselves; the plan does not sign packages, revoke external client keys, or close the complete signing/security macroarea.


## r173 — Administrative audit operations CLI
The audit lifecycle now has a standalone command (`python -m packsphere.audit_cli`) supporting `stats`, `list`, `export`, and `prune`. Filters include tenant, outcome, and timezone-aware date intervals. CSV export uses exclusive owner-only file creation; audit retention is preview-only unless `--confirm` is supplied. This closes the application-level audit inspection/export/retention workflow, not transactional audit coverage of all application mutations or infrastructure-level guarantees.


## 0.1.0-r172 — Mirror job diagnostics lifecycle (application-level complete)

- `python -m packsphere.mirror_job_reports --root STORAGE list|show|prune` exposes bounded diagnostic inspection and operator-confirmed retention cleanup.
- Read-only operations do not create storage directories. Report reads reject symlinks, nonregular and oversized objects, and detect inode replacement or mutation.
- `prune` previews by default, and `--confirm` explicitly enables removal of eligible stale reports; no active job is stopped or altered.
- This closes the local mirror **diagnostic-report operations** workflow, not distributed locking, artifact publication, or production HA certification.

## PackSphere 0.1.0-r170

r170: offline bundle restore now stages all files before atomic no-overwrite Linux publication; failed extraction does not expose a partial target. Requires renameat2 and final filesystem durability checks.

## r169 — Non-fiscal billing mutation audit: application-level closed
The draft, review, and receipt workflows emit audit events atomically. Both single/batch receipt audit failure paths now roll back internally, with recovery and replay checks. This bounded non-fiscal billing-audit subsystem is locally complete; global administrative audit, PostgreSQL integration, fiscal billing and payment-provider verification remain open.


### r168 — Billing audit scope
Billing draft creation and review transitions persist audit records in the same SQL transaction; audit failure rolls back the business mutation, while idempotent replay does not create new audit records. This does not cover all administrative operations or fiscal billing.

## 0.1.0-r166 — PostgreSQL restore destination preflight

Restore now checks the target database for existing user relations using psql before applying pg_restore. It fails closed on nonempty, malformed or failed preflight output. `--allow-existing` explicitly bypasses this preflight, without enabling destructive `--clean` or implicit activation. This is not an atomic target isolation mechanism or a distributed backup.

## 0.1.0-r165 — Two operational safety workflows

- OCI POSIX upload maintenance: `--dry-run` no longer creates missing lock files, making the preview genuinely read-only. Cleanup still locks candidate uploads before deletion and cannot substitute distributed S3 fencing.
- Post-restore authenticated smoke checks: disable all HTTP redirects so credentials and bearer tokens cannot be forwarded to unintended destinations. Redirect responses are treated as failed checks.
- These two bounded workflows are fully exercised in local tests. Live OCI multi-writer and real recovered deployment checks remain required before production certification.

## 0.1.0-r164 — Mirror reconciliation metadata safety
Offline mirror state and publication-intent metadata are read via no-follow descriptors with bounded reads and mutation detection. This is not distributed physical fencing.

## 0.1.0-r163 — Administrative closeout CLI (completed standalone export/verification)

- `python -m packsphere.billing_closeout_cli export TENANT_ID /secure/closeout.json` exports a non-fiscal tenant portfolio under a PostgreSQL repeatable-read read-only transaction, creating an exclusive mode-0600 file.
- `python -m packsphere.billing_closeout_cli verify /secure/closeout.json` checks the canonical digest and record consistency offline without database credentials.
- Outputs are administrative records, not tax invoices, bank payment confirmations, digital signatures, or independently attested snapshots.


## 0.1.0-r162 — POSIX artifact reconciliation (functional scope complete)

Read-only POSIX artifact reconciliation checks tenant isolation, missing and orphan objects, content digests and sizes, unexpected entries, bounded scans and CLI failure status. Uses pinned tenant-directory and object file descriptors, refuses symbolic links/special objects, and detects replacement or mutation while inspecting. Never deletes or repairs artifacts. This closes the local POSIX **reconciliation/diagnostics** workflow at the software level; it does not certify distributed fencing, repair, production storage or database transactions.


## 0.1.0-r160 — Administrative billing closeout

Introduced `packsphere.billing_closeout.closeout` and `verify_closeout`: bounded, tenant-isolated paginated portfolio snapshot using a fixed high-water mark, canonical SHA-256 and verification; non-fiscal and no payment-provider assertions. Requires database snapshot isolation for a strictly atomic cross-page point-in-time view.

r159: OCI remote replication validates PostgreSQL lock ownership and live queue lease immediately before and after remote import; remote publication remains potentially uncertain on mid-import connection loss. Physical fencing and real multinode integration remain open.

r158: PostgreSQL advisory-lock liveness and heartbeat fail-closed guards added for cooperative mirror/OCI workers. Physical fencing on shared filesystems and multinode verification remain open.

## 0.1.0-r157 (2026-10-15)

- Implemented inspected, explicit-target PostgreSQL restore for online pg_dump archives. It refuses unsafe credentials in command arguments, does not activate the installation, and does not make PostgreSQL/S3/POSIX snapshots atomic. Distributed fencing, HA, payments and infrastructure certification remain open.

## 0.1.0-r156 (2026-10-15)

- Add functional online PostgreSQL `pg_dump` custom archive with private output, cleanup on failure, fsync and MVCC snapshot semantics. Does not solve cross-system S3/POSIX consistency or certify infrastructure.

## 0.1.0-r155

The local recovery source witness now uses file descriptor-relative traversal and rejects unsafe directory entries. This is defense in depth, not physical distributed fencing or an online consistent snapshot. Remaining production requirements are unchanged.

## 0.1.0-r153

Local source consistency witness implemented and tested. Distributed physical fencing, online consistent backup, commercial payments, full audit transactionality, and infrastructure certification remain open.

## 0.1.0-r122 — Tenant-isolated non-fiscal billing previews
Deterministic, read-only period previews with explicit non-fiscal status, decimal tax simulation, canonical SHA-256 integrity verification and authenticated tenant endpoint. No legal invoicing or payments supported.

## 0.1.0-r121 — Generation-bound offline capture and cooperative serialization
Offline capture now supports a fixed external freeze generation token and serializes same-host captures with a symlink-safe advisory lock. All cross-host fencing and online backups remain unverified and incomplete. See docs/COORDINATED_CAPTURE_R121_EN.md.

#### r101: Bounded S3 export and incomplete-export quarantine

S3 downloads are now bounded during transfer by their listed object size; exports in progress or failed are marked incomplete and cannot be verified or restored. Successful exports synchronize directory metadata before completion. Source listing and database quiescence are still operator requirements.


#### r100 S3 recovery verification
S3 export supports `--verify-source-after` to read back and compare the entire source inventory after export, detecting mutations during capture; cyclic listing pagination is rejected. Source writes must still be stopped: this check is not an atomic DB+S3 snapshot.

### r97 — guided staged recovery

New `packsphere-recovery-run` verifies the recovery set, preflights S3 and stages local + optional S3 restore. It does not automatically import PostgreSQL or activate secrets; remaining infrastructure tests required.

## 0.1.0-r94 — Strict S3 disaster recovery destination verification
- Optional strict target verification inventories all tenant blobs in S3, detects unexpected objects, duplicates and pagination cycles; non-destructive, supports CI exit status.
- Full coordinated DB/OCI/S3 backup and physical distributed fencing remain open.

## 0.1.0-r93 — S3 safe conditional recovery

- S3 restore conditional writes, verified resume and read-only target verification; conservative failure on conflicts.

## 0.1.0-r88 — Unpublished snapshot cleanup on publication rejection

Mirror publication now cleans only the snapshot and inventory created by a rejected transaction; a previously published CURRENT remains unchanged. If CURRENT was already changed before a database commit error, the published files are retained for explicit reconciliation rather than unsafely deleted. PostgreSQL-backed fencing remains cooperative and is not physical fencing.

## 0.1.0-r87 — PostgreSQL publication transaction barrier

- Lock the GlobalJob row and verify the live lease token within a PostgreSQL transaction spanning the mirror CURRENT pointer replacement.
- Fail closed on SQLite workers and expired job leases; use unique fsynced temporary pointer names.
- This cooperative barrier does not guarantee physical fencing on distributed filesystems after database connectivity loss.

## 0.1.0-r86 — Scheduled OCI replication

PostgreSQL-coordinated periodic OCI replica admission to the Global Queue, bounded intervals, duplicate suppression and retry throttling. End-to-end distributed filesystem fencing remains unverified.

PackSphere 0.1.0-r85: verified remote OCI pull/import pipeline and queued administrative execution (operator-configured).

PackSphere 0.1.0-r77 — Five mirror hardening closures: HTTP streaming progress, FTP/S3 progress, bounded admin diagnostic downloads, retention cleanup and crash-durable snapshot pointers. Live multi-pod/S3/FTP validation remains open.

PackSphere 0.1.0-r76: mirror job progress counters, protected per-job diagnostic reports and administrative status API.
PackSphere 0.1.0-r75: queued asynchronous mirror execution, administrative job history and retry of failed mirrors.

## 0.1.0-r71 — Post-restore authenticated read-only smoke checks
Added isolated live application validation, health and release checks, authentication, tenant and artifact listing, HTTPS and credential-file safety, regression tests, bilingual operational guides. No destructive operations.

r68: branding delle copertine completato e snapshot configurazione non sensibile nel bundle offline implementato; Secret e recupero S3 ancora da completare.

r57: OCI POSIX publication journal wired into monolithic and resumable finalization; automatic post-crash repair remains open.

## r51 — POSIX OCI interrupted-upload durability
Completed in source: resumable PATCH/PUT stream failure rollback to acknowledged offsets, durable rollback on length mismatch, directory fsync after atomic blob rename for monolithic and resumable publication. Tested helper primitives and HTTP resume workflow.
Remaining: cross-system PostgreSQL/POSIX transaction recovery, S3-native fencing, multi-pod fault-injection and broader application roadmap.

r43: manutenzione OCI con elenco paginato e statistiche degli upload attivi; restano incomplete le quote OCI persistenti, S3-native, HA e il recovery distribuito.

## r33 — Audit amministrativo
Implemented: persistent audit, role-restricted search/export/pagination, 365-day retention, manual and scheduled purge, dashboard filters, migration and tests. Pending for production: fail-closed critical audit, immutable remote forwarding, trusted proxy IP attribution and HA validation.

## r31 — Generic upload storage admission
- Implemented and locally tested: persistent reservation lifecycle for generic file uploads, safety validation, regression tests.
- Outstanding: OCI integration, S3-native publication, multi-pod crash tests, public-service readiness.

## r28 changes
- PostgreSQL transaction-scoped admission locks for generic uploads; OCI quota reservations still require work.
- Reject stale job lease ownership even if the recovery scanner has not run.
- Dashboard release metadata served dynamically.
- Production and multi-pod integration certification outstanding.

## r27: fenced job claims
Lease claim credentials now prevent old workers from renewing or finalizing reclaimed jobs. This is database-level fencing only; external writes still need idempotent/conditional operations.

PackSphere 0.1.0-r22: database backups and authenticated asynchronous backup mirroring implemented. Not production certified. True HA, full artifact backups, distributed fencing and automated failover still pending.

# PackSphere 0.1.0-r20

Implemented and locally tested: local/NFS/CephFS artifact POSIX adapter, S3/Ceph RGW generic artifact adapter, checksum validation, tenant-specific object keys, deployment wizard/backend configuration. CI and Docker/Kubernetes packaging present. Existing OCI and APT/RPM publishers still use POSIX paths and require separately mounted persistent storage with appropriate locking guarantees.

Outstanding: full S3-native OCI and APT/RPM metadata, per-tenant storage mappings, production multi-pod certification, signing policy enforcement, native install tests, complete billing/invoices, PDF docs and third-party licensing audit. No public-production certification; no commit has been performed.

## Revision 21 — read-only remote mounts

Implemented: WebDAV v1 read-only browse/download, user-scoped revocable mount credentials, filtered admin tenant/project selection, dynamic permission checks, supported POSIX repository browse and S3-backed artifact download, bilingual mount guides and tests.

Pending: DAV billing, full OCI virtual mounts, SFTP gateway, signed APT/RPM certification, OCI client certification, full S3-native repository metadata, commercial billing, PDF manuals, real client and cluster validation. First commit remains on hold per user instruction.


### 0.1.0-r23 — Global job admission and upload/quotas
Global queue framework with PostgreSQL admission locking and default concurrency 4 (existing synchronous endpoints are not yet enqueued); persistent admin-controlled upload limit 500 MiB, user default quota 5 GiB (admin unlimited), Ingress 1500 MiB configurable via wizard. Existing DBs: run migrations/0003_jobs_quotas_limits.sql.


### r24
Implemented: leased global job queue, worker heartbeat, automatic stale-job recovery, bounded retry attempts, admin failed-job retry, SQL migration, tests. Remaining: migrate all synchronous operations to queue; distributed deployment certification; complete S3-native repository support, APT/RPM/OCI interoperability and billing.

### r25
Completed (wizard level): granular Kustomize deployment resources; HAProxy and NGINX ingress options; modern and legacy ingress class selectors; configurable workload-specific nodeSelectors; automated wizard generation tests. Pending: HAProxy body-size enforcement in actual controller configuration, real-cluster server-side dry-run and deployment, external PostgreSQL placement and remaining platform features from prior revisions.

### r29
Completed: tenant-wide OCI blob admission locking on shared POSIX storage; nullable quota handling; exclusions of temporary files; test coverage of monolithic and chunked quota paths. Pending: S3-native distributed admission, combined quota across artifact families, actual Docker/Podman and Kubernetes integration certification.

### r30 — Storage reservation foundation
Implemented and tested: SQL-backed per-tenant reservations, advisory locking (PostgreSQL), per-user checks, idempotent requests, TTL bounds, active-reservation totals, commit/cancel state machine, cross-tenant rejection, expiration cleanup, six REST endpoints and migration 0006. Outstanding: wire existing upload entrypoints and OCI/S3 paths to reservation lifecycle, concurrency tests on PostgreSQL, external storage fencing, end-to-end certification.

## r32 — OCI integrity hardening (development)
- Completed: improved checksum verification for served blobs and manifests and referenced descriptors; rejected symlinks at OCI read/write boundaries, protected immutable destinations and tag pointers, hardened upload sessions and tag listing.
- 22 changes recorded in docs/R32_SECURITY_EN.md. These are grouped code-level interventions, not 22 independently certified features.
- Not complete: S3-native OCI operations, distributed storage quota reservations, full queue integration, commercial billing, production HA and end-to-end Docker/Podman certification.


### 0.1.0-r34 — Audit purge improvements
Retention (default 365 days) and page size (default 10) are administrator-configurable. Administrators can preview and purge by configured retention, explicit timezone-aware UTC cutoff, or retaining the newest N records. Deletion is bounded per batch and does not modify automatic retention settings. / Retention e paginazione configurabili; purge manuale per data o mantenendo gli ultimi N record, con anteprima.

## 0.1.0-r35 — Audit query hardening
Audit filter validation, redacted resource paths, administrator-only outcome totals and broad adversarial regression matrix. Critical production blockers remain unchanged: signed APT/RPM, OCI client certification, distributed storage/HA, complete billing and real deployment validation. First commit is still deferred.

## r37 — documentation rebuilt
All 12 role-oriented, bilingual PDFs now contain structured instructions, a generated API reference, topical source guidance, TOCs and visual architecture diagrams. Release metadata (revision, build, release date, author, email, GitHub URL) is present. Generation and consistency checks are automated. Real deployment screenshot capture and a live UI walkthrough remain required for final documentation certification. Public production readiness is not claimed.


### Revision 0.1.0-r38 / Revisione 0.1.0-r38
OCI streaming checksum, bounded manifest upload, 24-hour session expiry and resumable upload range validation. Full S3-native registry and production certification remain outstanding.

### r40 OCI reliability
OCI tag pagination, secure lock/policy handling, immutable content integrity checks and manifest media-type consistency are implemented and regression-tested. Persisted OCI reservations, S3-native backend and real multi-pod certification remain unfinished. This cycle does not claim more than 100 independent functional features.

## r41 — sicurezza OCI
Controlli aggiuntivi per directory, lock, dimensioni degli upload e manifest. Supporto S3-native e quote unificate ancora da completare.


### OCI expired upload maintenance (r42)
Authenticated publish credentials can inspect `GET /api/oci/{tenant}/{repo}/uploads/maintenance` and preview or execute `POST` with `dry_run=true|false&limit=1..1000`. Cleanup rechecks expiry under nonblocking file locks to avoid active uploads. Filesystem OCI only.

## r44 — Automatic POSIX OCI upload cleanup
Completed: independent bounded OCI cleanup scheduler with secure path checks, per-upload nonblocking locks and inode/age rechecks, Compose service, optional Kubernetes CronJob, bilingual instructions and tests. Pending: distributed S3-native cleanup, DB quota reservations in OCI, full artifact accounting and HA certification. The requested >100 independent functional changes were not achieved in this release.

## r45 — Selective OCI recovery

Implemented: tenant and repository filters, per-run byte budget, budget reporting, no-follow inode/age recheck, strict CLI and API argument validation. Still open: PostgreSQL-backed OCI reservations, S3-native distributed cleanup, unified accounting and HA failover.

## r46 — OCI integrity inventory
Implemented: authenticated read-only paginated inventory of blob digests with integrity checks, per-page size accounting and unsafe path reporting. Pending: durable OCI reservations, unified usage ledger, S3-native OCI and multi-pod validation.

r47: added paginated OCI tag-pointer/manifest integrity diagnostics. OCI persistent quota integration, cross-format accounting, distributed S3 reconciliation and real infrastructure tests remain outstanding. No commit performed.

r48: implemented publisher-scoped OCI POSIX metadata summary with counts, byte totals and unsafe entry reporting. This is not durable OCI quota admission, not S3-native, and not automatic reconciliation. First commit remains deferred.

r49: Scheduled stale POSIX OCI upload maintenance is functionally complete in code and deployment manifests (dry-run, purge, CLI, Compose, Kubernetes CronJob, safety locks, error exit and regression tests). Actual cluster validation and S3-native cleanup are separate outstanding tasks. First commit still deferred.

## r50 — Tenant-wide cross-format admission on POSIX
Completed in code: tenant quota checks aggregate committed generic artifacts and OCI blobs in both upload directions. Monolithic and resumable OCI finalization use durable PostgreSQL admission reservations under the shared tenant advisory lock; existing POSIX publication locks are retained. Cross-format quota tests pass. Outstanding separate features: publisher-specific OCI quotas, fully atomic external-object fencing/recovery, S3-native registry, HA certification and real multi-pod testing.

### r52
Completed in code: guarded recovery of expired, orphaned OCI monolithic staging files on POSIX, with CLI and Kubernetes CronJob integration and regression tests. Still open: transactional crash reconciliation between PostgreSQL and filesystem, S3-native recovery, HA validation.

### r53: closed code-level feature
Daily cleanup of abandoned, expired PostgreSQL storage reservations via dedicated worker/Compose/CronJob. Dry-run, tenant-filter, bounded batches, transaction-scoped locking and idempotency verified. Full reconciliation of committed OCI publications after a crash remains open.

### 0.1.0-r54
- Completed: read-only POSIX artifact reconciliation CLI and test coverage for orphan, missing, corrupted and unsafe content.
- Outstanding: crash-safe transactional write journal and repairs, S3-native cross-system recovery and distributed fencing. Do not claim automatic reconciliation complete.

### r55 publication intent journal
Persistent intent state machine, idempotent tenant-scoped registration, migration and conservative read-only recovery assessment are implemented and locally tested. Integration into all upload endpoints, cross-resource atomicity, and automatic repair after a crash remain OPEN.

### r56 generic artifact journal integration
Authenticated and CI generic-file upload routes now write durable POSIX publication intents before final storage writes, re-lock and recheck name/quota, then finalize intent alongside usage/metadata. Verified by HTTP tests. **Complete** for generic POSIX uploads; OCI, S3, and automatic cross-system recovery remain open.

## r58 recovery closure
- Completed: conservative, idempotent verified journal finalization for generic POSIX artifacts with existing database metadata and SHA-256 verification; preview and explicit apply CLI.
- Still open: OCI repository-aware recovery, safe automatic repair of missing metadata, distributed S3 recovery and live multi-pod testing.

- r59: OCI POSIX publication recovery with persisted repository identity and safe verified journal completion implemented; distributed S3 recovery remains open.

### r60 recovery reporting
- Completed: database-side age cutoff before recovery pagination and nonzero CLI status for unresolved verified recovery cases. POSIX only, with automatic repair limited to checksum-proven completed publications.
- Pending: S3 distributed recovery, full multi-pod/failure-injection certification, general self-healing of incomplete writes.


Release r61: Scheduled verified POSIX publication recovery worker with preview, opt-in apply, monitoring, Compose and optional Kubernetes CronJob. S3 recovery remains unsupported.


PackSphere 0.1.0-r66: Scheduled recovery now allocates its global scan budget between OCI and generic artifacts to prevent format-level starvation.


### 0.1.0-r66 — Verified offline SQLite backup restoration
- Add `packsphere-backup-restore` verification and safe offline restore to a new SQLite file.
- Enforce catalog SHA-256/size, SQLite integrity checks, no-overwrite destination and fsync.
- Add repeatable restore/corruption regression tests and bilingual restore guidance.


## r65 — Verified POSIX artifact snapshots
`packsphere-artifact-snapshot` creates, verifies and safely restores artifacts to a new directory. Offline, POSIX-only, NOT a coordinated PostgreSQL+storage disaster-recovery bundle.


## r66 — Offline coordinated recovery bundle
New `packsphere-offline-bundle` creates, verifies and stages a combined database dump + POSIX artifacts under an operator-enforced write freeze. PostgreSQL import, S3 and live snapshot atomicity remain out of scope.


## 0.1.0-r67 — Verified offline PostgreSQL bundle restore

Bundle restore can optionally stage POSIX artifacts and import a custom PostgreSQL dump into a separate empty database, with explicit source identity checks, verification, and single-transaction restore. Real PostgreSQL validation remains required.

**r69:** Encrypted secrets bundle export/verification/staging/decryption implemented and locally tested; Kubernetes/cloud secret activation and real disaster-recovery drill remain open.

### r70
- Offline bundle staged preflight and safe configuration export: implemented locally. Automatic live activation and Kubernetes Secret application: not implemented.

## r73 remote mirror
Implemented a POSIX snapshot mirroring engine for nine protocol identifiers (HTTP, HTTPS, WebDAV, WebDAVS, FTP, FTPS, S3, rsync, SCP). Scheduled CLI, optional Docker Compose profile and Kubernetes CronJob are included. Remaining: administrator UI, secret lifecycle, direct APT/RPM/OCI publication, multi-node distributed fencing, protocol interoperability.


PackSphere r78: mirror snapshots now include SHA-256 inventories; `packsphere-mirror --config ... --root ... --verify-current` checks CURRENT, source redirects are restricted, S3 destination duplicates are refused, and inventory retention follows snapshots.

## r79 — Tenant mirror access and publication lease guard
Authenticated read-only tenant mirror listing, inventory and downloads; pre-publication lease renewal required by queue worker. Multi-node fencing and deployment verification remain pending.


### r80 mirror delivery
Verified tenant-bound APT/RPM mirror read-only GET/HEAD endpoints with scoped service-token authentication; native apt/dnf can use upstream metadata as-is. Remote transfer and repository signing are not changed.


0.1.0-r82: mirror redirect validation for manifest/WebDAV listings; full manifest preflight; 100k inventory limit; cross-protocol file/path collision protections. Distributed fencing and OCI replication still open.

### r82 verification scope
HTTP/HTTPS verified incremental reuse and a second lease check at the publication barrier are locally tested. Full multi-pod distributed fencing, deduplicated object storage, cross-protocol incremental fetch, OCI replication, and real-world protocol interoperability remain outstanding.

### r83
- Implemented verified operator-driven OCI image-layout import through authenticated registry APIs; dry-run checks complete reachable OCI graph. Scheduled remote OCI registry replication is still open.
- Added PostgreSQL session advisory lock around Global Queue mirror execution; storage-level distributed fencing and actual multi-pod certification still open.

### r84 progress
Remote OCI registry acquisition with digest verification and non-destructive staging is implemented as an operator CLI. Combined with the r83 local OCI import API this supports a **two-step**, manually orchestrated OCI replication path. Automatic scheduler/Global Queue integration for OCI, credential challenge flows, and complete distributed fencing are still open. Real server/cluster certification pending.


## r90 – Full mirror integrity audit

Added `packsphere-mirror-audit` for non-destructive fleet-wide verification, safe JSON reports and CI exit codes. Physical fencing, S3 disaster recovery, signature completion, billing and live multi-node tests remain open.

## r91: Offline S3 tenant blob export

New `packsphere-s3-recovery export|verify` verifies S3/Ceph RGW tenant blob storage in a new directory. Requires stopped writers; S3 restore to absent target keys with read-back verification is available; OCI object namespaces and complete disaster recovery remain open.
\n### r93 status\n- S3 offline `verify-source` compares the entire source tenant-blob inventory and content to its local verified export; cannot guarantee atomic S3 snapshots without externally quiescing writers. Full OCI namespace, physical fencing, and real multi-node certification remain open.\n
## r95 — Recovery-set attestation
Offline operator-quiesced DB/POSIX bundle and tenant S3 export can be bound and independently reverified with `packsphere-recovery-set`; full online atomic recovery, other S3 namespaces and physical distributed fencing are still open.

### 0.1.0-r98 — coordinated offline PostgreSQL import (operator-controlled)
The recovery-run CLI supports --postgres-source and --postgres-destination together, importing the verified PostgreSQL dump into an existing empty separate database after local verification and S3 preflight, before optional S3 transfer. Import does not activate secrets/configuration. A remote S3 failure can occur after database import; inspect the retained staging and rerun S3 recovery explicitly. Writes must remain quiesced. This does not provide atomic recovery or physical fencing.

### r99 — verified recovery resume
An interrupted S3 restore can now resume using its existing local staged directory only when a persisted, checksummed checkpoint matches the verified recovery set. No automatic PostgreSQL reimport or credentials activation occurs. This does not provide online atomic backup or physical distributed fencing.

**r104:** S3 backup now supports explicit full-bucket object namespace coverage with verified recovery; integration tests with real Ceph RGW, PostgreSQL/storage fencing, online atomic backups, IAM policies, and production disaster recovery remain open.

### r106 validation scope
Mirror publication now refuses new work when CURRENT does not match a verified
state record. The offline reconciliation procedure remains operator controlled.
This is not physical fencing, multi-node HA certification or a substitute for
external PostgreSQL/CephFS/NFS tests. The remaining roadmap is not complete.


PackSphere 0.1.0-r119: local fail-fast recovery staging exclusion using inode-stable, mode 0600 flock locks; see docs/RECOVERY_EXCLUSION_R119_EN.md and docs/RECOVERY_EXCLUSION_R119_IT.md. This does not provide multi-node fencing or online backup consistency.


## 0.1.0-r120 — Coordinated capture attestation hardening
The coordinator now requires a positive attestation verification, durable attestation-directory synchronization, final freeze validation and fail-closed cleanup. This is not online backup or physical distributed fencing. See docs/COORDINATED_CAPTURE_R120_EN.md.


## 0.1.0-r136
Trusted APT/RPM metadata signer allowlist and rotation/revocation verification (policy opt-in); see docs/SIGNING_POLICY_R136_EN.md and docs/SIGNING_POLICY_R136_IT.md. Not production-certified.


## 0.1.0-r137 — enforced repository signer policy

Administrator-configured active/retired signers are enforced during repository publication and rollback. Production deployment must explicitly opt into signed-only mode; individual RPM signature validation and real-client certification remain open.

Release 0.1.0-r138: enforced RPM package signature validation whenever repository signer policy is configured. / Verifica obbligatoria delle firme dei pacchetti RPM con policy firmatari configurata.

## 0.1.0-r140 — signed-only deployment gate

Reject repository publishing and rollback when strict signing is requested without a valid administrator-managed signer policy. Explicitly document remaining RPM signer-binding and live certification gaps.


## 0.1.0-r141 — Isolated RPM trust / Trust RPM isolato

RPM package signature checks now use a temporary RPM trust database containing only fully fingerprint-validated administrator-supplied public keys (`PACKSPHERE_RPM_TRUSTED_KEY_DIR`) when an active policy is configured. Local tests pass; end-to-end DNF, centralized key lifecycle and global transactional audit remain open. See `docs/RPM_ISOLATED_TRUST_R141_EN.md` and `docs/RPM_ISOLATED_TRUST_R141_IT.md`.


## 0.1.0-r143
RPM trust-directory permissions, package-directory symlink rejection and package mutation detection; see docs/RPM_HARDENING_R143_EN.md. Not yet production-certified.

### r144
RPM trust key snapshot hardened and regression-tested. Full security macroarea is NOT closed: private key lifecycle, transaction-wide audit, and real APT/DNF signing tests remain outstanding.

### r145 — isolated APT signature trust / verifica APT isolata
When a repository signer policy is configured, APT signature verification uses only pinned operator-provided public keys from `PACKSPHERE_APT_TRUSTED_KEY_DIR` in a temporary GnuPG home; missing, unsafe, duplicate, revoked or unexpected keys cause rejection. / Con policy di firma configurata, la verifica APT utilizza esclusivamente le chiavi pubbliche autorizzate in un ambiente GnuPG temporaneo; chiavi mancanti, insicure, duplicate o revocate causano il rifiuto. This does not complete transactional audit or production certification.

### r146 production readiness gate
Three domains have explicit evidence requirements, but all original macroareas remain pending until independently validated. The gate is a conservative admission control, not the missing integrations or real-world certification.

### r147
Production evidence integrity can now bind reports to bytes using --report-dir. The three macroareas remain open pending implementation and real infrastructure validation.

PackSphere r148: strict production evidence mode (`--strict --report-dir`) and case-insensitive duplicate signing-policy validation; this does not certify infrastructure.

- r149: attested S3 configuration may be applied explicitly during recovery staging after verified object restore; remote post-check and operator activation remain necessary.


PackSphere 0.1.0-r150: S3 configuration remote postcheck and conservative idempotent resume; no automated activation.

### r151 status
Exact recovery of supported reversible absent S3 settings is implemented with explicit opt-in and simulated regression coverage. Disaster recovery remains incomplete: online multi-store consistency, ACL/IAM scope, automated activation and real Ceph RGW verification are still outstanding.

## 0.1.0-r152
Authenticated evidence manifests (optional HMAC) implemented and locally tested. No original end-to-end macroarea is certified complete. Distributed fencing, consistent online backup, full recovery, transactional audit, HA, fiscal billing and real payment processing remain open.

## r161
Standalone PostgreSQL database backup/inspect/restore CLI implemented and locally tested. This bounded software workflow is complete, NOT certified against a real PostgreSQL instance and NOT a full distributed DR recovery. Fencing, HA, S3/POSIX coherence, fiscal billing and audit remain open.


### r167 — Transactional receipt audit
Billing receipt creation and batch insertion now write an audit record in the same database transaction. Failure to persist the audit record aborts receipt writes (fail-closed); idempotent replays do not duplicate audit events. Audit event() supports commit=False for transaction owners. External payment verification and tax invoicing remain out of scope.

### r171 — Transactional outbox operations / Operatività outbox transazionale
The usage-ledger outbox now has a dedicated operator CLI (`python -m packsphere.outbox_cli`) with `stats`, `dispatch`, tenant-scoped `dead-letters` and confirmed `requeue`. Retries and dead-letter handling remain durable and idempotency relies on event keys. Use trusted administrator access; the CLI does not replace external payment providers or multinode infrastructure tests.

La coda transazionale di utilizzo dispone ora di una CLI operativa con statistiche, invio degli eventi, ispezione dei dead-letter filtrata per tenant e reinserimento esplicito tramite `--confirm`. Non rappresenta billing fiscale e non sostituisce i collaudi multinodo.


### Offline recovery drill evidence (r176)
Use `python -m packsphere.recovery_drill ATTESTATION BUNDLE S3_EXPORT NEW_DEST --report /secure/drill-report.json` to perform a non-activating rehearsal and export an exclusive, durable JSON record. To validate it on an isolated machine, call `packsphere.recovery_drill.verify_report(path)`; SHA-256 detects accidental or unauthorized modification but is not a digital signature and does not certify PostgreSQL, S3, failover, or physical fencing. Never use a successful offline rehearsal as production activation approval.


### r177
Publication recovery journal transactions across generic and OCI families are atomic at database level; physical fencing / network partitions remain unvalidated.

### r178 — S3 reconciliation / riconciliazione S3
Read-only source/export/target reconciliation is implemented and covered by local tests. Production Ceph RGW and cross-system online consistency remain unvalidated.

### r185
Three major-area reliability defects addressed, **not certified closed**: cooperative HA lease race, DR attestation integrity authentication, and mirror publication self-deadlock. Physical fencing, online consistent DR, and real multinode failover still require integration work.

### r187 HA admission safety
Global job admission now validates effective concurrency before counting/claiming jobs and rolls back rejected settings, releasing the PostgreSQL admission transaction lock. Cluster failover certification remains open.

### r190 HA retry safety
Queued records with attempts at or above the configured maximum are terminalized before leasing (inside queue admission). This closes a fourth-attempt path after administrative/legacy requeue. Physical distributed fencing, coherent online DR, fiscal integrations and real multinode certification remain open.


### 0.1.0-r191 — Mirror release ownership
Mirror advisory lock release now verifies PostgreSQL ownership, fails closed on a false unlock result, rolls back on error, and never unlocks an invalidated connection. This does not provide physical CephFS/NFS fencing.


### r193: advisory lock release hardening
Failed PostgreSQL unlock or commit now invalidates the session rather than returning an uncertain backend to the pool. PID-lookup cleanup treats a false unlock as unsafe. Physical storage fencing remains outstanding.

## r194: HMAC-authenticated backup catalogs

The r194 backup catalog HMAC authentication binds inventory entries to a separately provisioned secret, and `backup_integrity --catalog-key-file` refuses unsigned or modified inventory data. This is an offline DR integrity improvement, not coherent PostgreSQL/POSIX/S3 snapshots or physical fencing.

### r196 — DR inventory consistency
Descriptor-pinned local backup scans are implemented and covered by regression tests. The scanner rejects a renamed/replaced backup root and changed archives. Coordinated PostgreSQL/POSIX/S3 snapshots and production cluster fencing remain open.

### r197 — Offline DR catalog safety (not production certification)
Reject authenticated but malformed catalog entries, Boolean sizes, unexpected entry fields, and local hardlinked archive aliases. Added adversarial regressions, documentation and regenerated versioned bilingual manuals. An authenticated catalog attests only to local file contents; it does not certify simultaneous PostgreSQL/POSIX/S3 snapshots or distributed fencing.

### r198 — DR catalog consumer invariants
Unified strict catalog entry validation across full inventory and per-archive integrity workflows. Duplicate names, injected fields, malformed digest/size, traversal and inconsistent inventory totals now fail closed, including correctly authenticated but malformed catalogs. Per-archive integrity also refuses hardlinked files. Tests cover adversarial signed catalog cases. This is offline application safety, **not** coordinated DB/S3/POSIX snapshots, physical fencing or HA certification.

### r199 — Recovery checkpoint safety

## r201 — Pinned local recovery staging inventory

Staged recovery checkpoint inventories hash file contents using O_NOFOLLOW-pinned file descriptors. The inventory now refuses hardlinked files and checks device/inode, size, timestamps and link count against the final path and both descriptor snapshots, failing closed on substitution or modification. Added focused adversarial regression coverage. This improves *local* staging integrity and does not make PostgreSQL, POSIX and S3 capture atomic or provide cross-node fencing.

## r201 — Pinned checkpoint and lock inode identity

Checkpoint reads now verify inode stability and lock acquisition validates the lock pathname identity. Local locks do not provide distributed fencing.

### r202 — Pinned offline recovery-set verification
Offline recovery-set attestation and digest reads now use O_NOFOLLOW descriptor-pinned regular files with inode, link count, size and timestamp consistency checks. Attestations refuse unexpected top-level fields and size-limit evasion. This is offline integrity hardening only: cross-system snapshot atomicity, physical fencing and HA production certification remain open.

## r209 — Read-only recovery preflight

`python -m packsphere.recovery_run ATTESTATION BUNDLE S3_EXPORT DESTINATION --preflight-only` validates the attested recovery sources, checks the unused local destination and optionally preflights an empty S3 target. It does not create staging, acquire a lock, import PostgreSQL or write S3. It is advisory and does not guarantee atomicity or physical distributed fencing.

## r210 — Offline administrative closeout semantic verification
The closeout verifier now recomputes settlement arithmetic, aggregate totals and status counts, verifies nested settlement digests and record ordering, rejects extra metadata and unsafe filesystem hardlinks, and detects concurrent mutation during file reads. This is non-fiscal evidence verification; external payment confirmation and fiscal invoicing remain out of scope.

### r212 — bounded portfolio snapshot
Read-only tenant-scoped administrative portfolio snapshot endpoint: `GET /api/tenants/{slug}/billing/portfolio/snapshot?through_id=&page_size=100&max_records=10000`. Aggregates verified paginated settlement totals with a bounded record count, high watermark, page digests and whole-result SHA-256. Does not verify banking settlement or fiscal invoices.

### r213
Portable read-only billing portfolio evidence export and offline semantic verification implemented and tested locally. External payment/fiscal integration, distributed DR, HA certification and whole-suite regression remain open.

### r214 status
Authenticated offline billing portfolio export/verification implemented. These are non-fiscal administrative records; external payment verification, fiscal issuance, distributed DR, HA/fencing and full hardware certification remain open.

## r215 — Authenticated, lock-coordinated readiness and rehearsal
Readiness now uses the shared recovery verification lock, refusing concurrent staging writers. Readiness and offline rehearsal accept HMAC key and require-authentication settings; no services are activated. Distributed fencing and live PostgreSQL/S3 certification remain open.

## r216 — Fail-closed PostgreSQL fencing acquisition

Distributed mirror and OCI replica session-lock acquisition now invalidates an
uncertain PostgreSQL connection if the advisory-lock request or its commit
fails, preventing a possibly locked backend from returning to the pool.
Busy locks remain non-destructive. Verified with simulated acquisition and
commit failures. This does not substitute for external physical fencing or
certify HA failover.

#### r217 fencing verification
The PostgreSQL mirror/OCI advisory-lock verification now invalidates sessions whose backend identity or lock state cannot be confirmed. The job fails closed. Multinode HA and physical storage fencing remain unverified.

### r218 — OCI replica scheduler batching
The PostgreSQL-coordinated OCI replica scheduler now reads the replica job history once per admission pass, instead of querying all jobs for every configured replica. Pending jobs and the latest non-dry-run job remain authoritative for admission and throttling. Tests cover multi-replica admission, throttling, pending exclusion, malformed job payloads and dry-run history. No production failover certification is implied.


### 0.1.0-r219 — OCI replica schedule reconciliation
Use only the latest non-dry-run job to decide whether a replica is pending; historical queued/running jobs cannot indefinitely suppress a replica after a newer terminal attempt. Tests cover both historical and current pending jobs. Multinode failover remains unverified.

### 0.1.0-r220 — Safer OCI replica scheduling

Scheduler now rejects invalid job names, fails closed for unknown last-job states and requires timezone-aware scheduling timestamps; this prevents ambiguous admission decisions.

### r226 — registro ricevute per tenant
- Endpoint GET `/api/tenants/{slug}/billing/receipts/ledger` con paginazione, watermark e limiti espliciti.
- Verifica offline `packsphere.billing_receipt_ledger.verify_page()` del documento, degli hash delle evidenze, dei totali per valuta e dei cursori.
- Il registro rimane amministrativo, non fiscale e non certifica l'avvenuto pagamento; SHA-256 rileva alterazioni ma non autentica il produttore.


### r227 — HA queue lease boundary and heartbeat finalization
Expired leases at the exact deadline are reclaimable; queue workers settle their heartbeat before finalizing jobs, and do not report success when the heartbeat cannot stop.

### r228 — HA worker drain and lease-confirmed completion
- Workers stop claiming new jobs on SIGTERM/SIGINT while allowing an active job to finish; idle waits can be interrupted.
- Mirror/OCI publication guards check/renew current lease ownership and fail closed on heartbeat or database failures.
- Mirror/OCI diagnostics do not mark a publication completed before the queue's terminal compare-and-set succeeds. When ownership is lost, the result remains uncertain and needs reconciliation.
- PostgreSQL advisory locks alone do not physically fence writes on NFS/Ceph/S3. Multi-node fault-injection testing remains required.

## r229 — terminal worker result consistency

Mirror/OCI workers no longer emit a `published` progress event before the job's database completion is committed. Transfer completion is represented by `transfer_finished_pending_commit`. Terminal reports use `completed` only after successful lease-fenced database finalization; rejected or unavailable database confirmation is recorded as `uncertain`, with an explicit diagnostic state. Worker heartbeat is stopped and joined before terminal updates, failing closed if still active. These are application-level safeguards; real external side effects after lease loss require reconciliation, physical fencing and multinode fault injection.

## r230 — outbox worker lifecycle

The transactional outbox dispatcher now handles SIGTERM/SIGINT with graceful batch drain, bounded CLI batch size, interruptible polling, and guaranteed engine disposal. This does not certify multi-node failover or external handler idempotency.

## r231 — Transactional outbox integrity and retry bounds

Outbox dispatch rejects duplicate JSON keys, unknown/missing payload fields, mismatched event identity, and boolean quantities masquerading as integers. Retry delays cap exponent growth even with anomalously high attempts counters. Dispatcher settings reject booleans. These checks preserve tenant-linked ledger validation. Local tests exercise malformed payloads and extreme retry counts; distributed outbox execution remains subject to real multi-worker validation.

PackSphere r234: export and verify tenant-scoped audit evidence offline with `python -m packsphere.audit_cli evidence FILE --tenant ID --hmac-key-file KEY` and `verify-evidence FILE --hmac-key-file KEY --require-authentication`. This is an administrative audit evidence feature, not a certification of complete transactional coverage.

## r242
Offline OCI layout integrity verification hardened and tested locally; remote registry interoperability remains unverified.

### r243 — Non-fiscal preview verification
The non-fiscal invoice-preview format now has independent semantic validation of rates, usage-line calculations and tax totals, beyond the original SHA-256 envelope check. Billing preview workflow verified with dedicated and billing regression tests; fiscal issuance and live-provider payment processing remain out of scope.

### r244 — Immutable non-fiscal draft lifecycle

The tenant-scoped draft list now supports `after_id`, `through_id` and `limit` (1–500), providing stable, bounded cursor pagination. `GET /api/tenants/{slug}/billing/drafts/{draft_id}` retrieves one stored immutable preview and returns 404 if absent or from another tenant. Both routes verify stored document integrity on read. Previews remain non-payable and non-fiscal. No changes to existing stored records or schema are required.

### r245 — PostgreSQL recovery content evidence
Read-only REPEATABLE READ logical row digests on four core tables, signed reference HMAC, offline destination comparison, strict allowlist and fail-closed mismatch handling. This does not perform or certify atomic POSIX/S3 recovery; a quiesced source and real PostgreSQL validation remain required.

### r246 — Complete PostgreSQL logical recovery evidence
The PostgreSQL DR evidence CLI supports `capture --all-tables` for all public application tables with authenticated full-inventory comparison and automatic rejection of missing/extra tables. Previous four-table v1 evidence remains supported. Source capture requires writer quiescence; neither POSIX/S3 consistency nor external failover is certified.

### r247 PostgreSQL schema reconciliation
Capture PostgreSQL table contents, public schema columns and sequence state using `python -m packsphere.recovery_pg_evidence capture SOURCE_URL evidence.json --hmac-key-file key --include-schema`, then compare with `verify DEST_URL evidence.json --hmac-key-file key`. Requires a quiesced source/target; sequence values are not MVCC snapshots and can change concurrently. This does not certify distributed PostgreSQL/POSIX/S3 atomicity.


### r248 post-restore smoke
Read-only deployment identity and revision validation via `python -m packsphere.post_restore_smoke https://HOST --token-file /secure/token --expected-revision 248`. Credential files are read by pinned private inode, with hardlink/symlink, mutation and size checks. No production environment changes.

### r249 reservation expiry worker lifecycle
- Storage reservation cleanup now supports graceful SIGTERM/SIGINT drain, interruptible polling and reliable engine disposal.
- Added injectable run loop, bounded parameters and tests for dry run, stop-before-start, stop-after-sweep and database failure.
- This closes the local worker lifecycle workflow, not distributed HA or storage reconciliation certification.

### 0.1.0-r251 local closure scope
- **Scheduled backup worker lifecycle:** locally complete (one-shot, periodic scheduling, graceful drain, disposal, explicit failure propagation). Backup integrity, replication and distributed leader fencing retain their independent qualification requirements.
- **Audit retention worker lifecycle:** locally complete (one-shot, periodic scheduling, graceful drain, disposal, validation and failure propagation). Multi-node test coverage remains pending.
- No production server or Git remote was modified.

### r251 operational workflow closures
- OCI POSIX stale-session maintenance and scheduled repository mirroring: graceful drain implemented and locally tested.
- Multi-node fencing, distributed DR, payments and fiscal invoicing remain outside these closures.

### r256 limitations
Audit intents are separate from business transactions. DR atomicity across PG/POSIX/S3 and physical fencing remain open.
\n## r259: audit/DR safeguards\n- Audit: bounded read-only reconciliation of unresolved durable intents via `audit_cli reconcile-intents`; unresolved means uncertain, not failed.\n- DR: strict acceptance checks complete v3 PostgreSQL schema inventory before remote comparison.\n- Neither audit transactional atomicity nor distributed DR fencing is certified.\n
### r259 — audit reconciliation cursors and strict DR identity binding

- Audit: `reconcile-intents` now supports `--after-id` and `--through-id` and reports a fixed `watermark`, `next_after_id`, and `has_more` for safe bounded pagination of unresolved operations. A missing outcome remains **uncertain**, never automatically failed.
- DR: strict activation refuses PostgreSQL content evidence for a different database when `--expected-postgres-database` is specified, before the destination content comparison.
- Neither change makes application writes atomic with audit intent or makes PostgreSQL/POSIX/S3 snapshots atomic. Full distributed DR and HA remain open pending integration and fault-injection testing.

- r262: Atomic audit expanded to ten additional application flows; global audit and distributed DR remain open.

## r264 — Audit OIDC e verifica remota DR
- L'emissione di credenziali CI GitHub OIDC registra l'evento audit nella medesima transazione SQLAlchemy della credenziale.
- Il gate DR rifiuta risultati di verifica S3 malformati, con contatori booleani o negativi, senza attribuire loro esiti positivi.
- Restano aperti l'audit atomico globale delle altre mutazioni, il fencing distribuito e l'atomicità PostgreSQL/POSIX/S3.

### r267 — Transaction-bound queue admission
`jobqueue.enqueue_in_transaction()` allows business records, audit events and queued
work to be committed in the same SQLAlchemy transaction. The legacy `enqueue()`
retains standalone commit behavior; failed serialization or DB operations roll
back without exposing partial jobs. This does not provide remote side-effect
atomicity or multinode fencing.


### r274 — POSIX backup write rollback
Failed exclusive backup writes remove only the inode created by that write; an existing or concurrently replaced backup is not deleted. Fault-injection tests cover partial copying, safe retry and no-clobber semantics. Distributed atomicity and complete DR remain open.

## r282 — PostgreSQL capture serialization and post-finalization revocation

- Coordinated capture optionally accepts `distributed_lock_engine` (SQLAlchemy PostgreSQL Engine) and mandatory explicit `distributed_lock_resource`. A PostgreSQL session advisory lock serializes **cooperating capture processes across hosts** sharing that resource. Set `require_distributed_lock=True` to fail closed when no engine is supplied. SQLite and other non-PostgreSQL engines are rejected.
- The session lock is verified on phase/chunk boundaries via the existing `assert_freeze` callback, including its backend identity. The caller-provided `freeze_assertion` and optional generation token are still mandatory.
- A freeze or lock failure *after* successful capture finalization now best-effort recreates `.capture-incomplete` and revokes the same-inode attestation; this also covers local capture-lock validation failures during context exit. Never treat a failed capture as activated.
- This is **capture-to-capture coordination, not actual writer fencing**: every application writer, external storage writer and PostgreSQL transaction must still be quiesced by an independently verified external barrier. Session advisory locks are cooperative and cannot fence rogue or isolated writers. Full cross-backend atomic snapshots and infrastructure failover tests remain open.
- Added 8 regression tests for required lock, busy lock, success, revoked generation, session loss, local-lock failure, attestation replacement and SQLite refusal.
