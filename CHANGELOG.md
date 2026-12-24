## PackSphere 0.1.0-r329 · RC

Protect metered snapshot downloads during recovery capture. Verify failed uploads and signed publication replay. Add Docker, Podman and Kubernetes restart checks and both native upgrade paths. Bind virtual HA and package checksums to one qualification run.

## PackSphere 0.1.0-r328 · 24 December 2026

**Early channel.** r328 adds file and OCI lifecycle, authenticated streaming replication, SFTP and DAV virtual access, user and credential revocation, shared job admission, audit, capture guards, HA templates, bilingual administration and an isolated subscription and invoice simulator.

Review [upgrade steps](docs/OPERATIONS_R328_EN.md), [console workflows](docs/UI_FEATURES_EN.md), [storage rules](docs/FILE_LIFECYCLE.md), [registry support](docs/OCI_LIFECYCLE.md), [sandbox contract](docs/COMMERCIAL_SANDBOX.md) and [validation](docs/validation/r328/RESULTS.md). Before upgrading r327, stop writers and verify the backup. Set PACKSPHERE_DATABASE_URL. Review `python scripts/migrate_postgres.py` and add `--apply` to install migrations 0014–0016. Check that the plan is empty before restarting all services at the same revision.

The commercial lab uses simulated EUR amounts and NON_FISCAL documents only. No live payments, outgoing callbacks or fiscal submission. S3 covers generic files and backups. OCI and repositories require POSIX. The [virtual HA lab](tests/lab/virtual/README.md) satisfies the HA criteria for both RC and production. Physical host and power tests are optional. Full registry conformance and site recovery remain separate. Earlier entries below preserve prior checkpoints.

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

## 0.1.0-r314
- Add digest-scoped OCI upload usage metering for monolithic and resumable uploads; reject mismatches and deduplicate retries.
- Refresh standalone development snapshot and verified global estimate.

## 0.1.0-r302 (2026-10-22)

CI read-only write protection; Compose mirror service fix; container toolchain and DEB/RPM payload adjustments; wheel metadata; OCI runtime upload caps; unlimited tenant quota persistence. Focused tests passed. Image installation, full suite, Ruff and real HA/DR tests still pending.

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

## 0.1.0-r270

- Atomic ledger/outbox/audit and authenticated artifact upload audit in one business transaction, with idempotency regression tests.

## 0.1.0-r269
- Make administrative failed-job retries transactional with row-level locking, consistent audit, and complete lease metadata reset.
- Add HTTP regression coverage for retry idempotency and stale lease cleanup.

## 0.1.0-r268
- Commit queue admission and corresponding audit record atomically for manual mirror, OCI replica, backup and mirror retry API endpoints. Roll back both on audit failures.

## r263 — DR regression alignment

Strict activation retains fail-closed independent-input preflight. Updated four legacy evidence tests to supply required HMAC key and added explicit no-I/O regression for missing authentication. Audit/DR global certification remains open.

## 0.1.0-r253 — Offline verification workflows

- OCI layout verifier: `python -m packsphere.oci_layout_verify /layouts --batch --max-layouts 100` verifies bounded direct child layouts and emits a per-layout JSON report (nonzero exit on failure).
- Receipt ledger: `python -m packsphere.receipt_ledger_verify_cli page-1.json page-2.json` verifies independently stored ledger pages, their continuity, watermark, tenant, digest and currency totals (does not certify bank payments).
- No deployment changes, migrations, or changes to running servers are required by these CLI additions.

## 0.1.0-r253 — OCI import credentials and receipt ledger integrity

Pinned OCI import credential reads reject hardlinks, invalid UTF-8 and concurrent modifications; administrative receipt verification rejects non-integer tenant identifiers even with regenerated digests. Regression tests added; no external provider, HA or disaster-recovery certification.


PackSphere 0.1.0-r241: production evidence admission file safety: pinned regular inode, hardlink/symlink rejection, mutation checks and strict JSON decoding.
## r241 — Independent PostgreSQL recovery readiness

Recovery readiness supports `--postgres-url`, `--expected-postgres-database` and `--require-live-postgres`. A read-only live check validates destination database identity, writable-primary status and core PackSphere schema tables; the gate rejects failures. This **does not prove restored row-level identity**, full transactional snapshot consistency, physical fencing, or atomic cross-storage cutover. Use only in isolated staging with writer quiescence.

## 0.1.0-r234
- Add bounded, tenant-scoped, optionally HMAC-authenticated portable audit evidence with offline validation and safe CLI export.

## 0.1.0-r233

- Add bounded, tenant-scoped dead-letter batch review with safe dry run and atomic validated requeue.
- Prevent invalid ledger-linked events from being replayed in a batch.
- Extend automated regression coverage for review, isolation, and batch safety.

## 0.1.0-r232

- Tenant-scoped outbox statistics, read-only dead-letter inspection, and optional ledger-validated requeue with regression tests.

## 0.1.0-r230

- Graceful signal-driven drain of the transactional outbox worker and interruptible polling.
- Bounds on dispatcher CLI options and guaranteed disposal of database engine on exit.
- Worker lifecycle regression cases for stop, one-shot, failure, and signal-handler restoration.

## r225 — Currency-safe receipt reconciliation

Manual non-fiscal receipt reconciliation now provides deterministic totals per currency; ambiguous cross-currency totals are null rather than silently added. The batch preview no longer requests a write row-lock; commit independently revalidates under a lock.  This does not verify bank payments or create fiscal invoices.

## r224 — OCI scheduled job configuration consistency

Scheduled OCI replica jobs now store a canonical SHA-256 of their validated definition. The worker rejects changed definitions before contacting a remote registry, preventing queued jobs from silently publishing to a changed destination. Manual jobs and older queued jobs without a digest retain backward compatibility.

### r224 — Secure OCI replica configuration loading
Replica job execution and periodic scheduling now share bounded (64 KiB), no-follow reads of replica definitions using pinned directory/file descriptors. Reject symlinks, hardlinks, non-private permissions, oversized files, and concurrent replacement/modification. Regression tests cover adversarial configuration files. This does not certify HA or multinode failover.


### r221 — OCI replica scheduling atomicity
PostgreSQL advisory-lock scheduling now explicitly rolls back the complete admission transaction on history reads, enqueue flush, or commit failures. This avoids retaining partial pending jobs and releases the transaction-scoped lock. Regression tests cover database errors, partial batches and successful admission. Real multinode failover still requires validation.


### r211
Optional authenticated billing closeout export and verification with HMAC key-file safety checks.

## 0.1.0-r208

- Coordinate read-only staged recovery verification with concurrent writers using shared destination locks.
- Reject absent, aliased, or substituted verification locks and fail closed on contention; preserve read-only behavior.
- Extend regression tests for concurrent verification and lock identity.

## 0.1.0-r207 - Recheck recovery lock inode identity after staged restore; reject vanished or replaced cooperative locks; add regression tests.

## 0.1.0-r206

- Propagate HMAC attestation key and required-authentication policy through staged recovery, read-only verification, S3 preflight and CLI; test fail-closed behavior before writes.

## 0.1.0-r195

- End-to-end HMAC-authenticated complete backup inventory creation and reconciliation; strict duplicate-key JSON parsing; bounded archive hashing; fail-closed discrepancy detection. Does not imply distributed DR certification.

r192: make PostgreSQL advisory-lock acquisition fail safe. A failed backend identification releases the acquired lock before returning the connection to its pool; if cleanup fails the connection is invalidated. Regression tests cover both branches. Physical storage fencing and real clustered validation remain open.

## 0.1.0-r189

- HA lease lifecycle now uses PostgreSQL server clock rather than individual worker clocks; uses `clock_timestamp()` after row lock acquisition to avoid stale transaction timestamps.
- Keep SQLite dev/test clock fallback. Add regression tests for clock selection and lease timestamp semantics.
- Not a certification of physical fencing, full disaster recovery, or fiscal billing.

## 0.1.0-r188
- HA: terminal lease expiry records a final timestamp; retry clears stale attempt lifecycle timestamps; claims use a single time sample.
- HA: regression tests cover terminal failure and reclaimed attempts.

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

## 0.1.0-r180 (2026-10-15)
- Harden OCI offline image-layout import: reverify digest-pinned immutable payload bytes immediately before publication, enforce 128 MiB per blob, validate secure token descriptors, refuse unsuccessful HTTP statuses and reject changed or symlinked blobs.

r179: Added standalone fail-closed APT/RPM public-key trust store preflight using the same isolated verifiers as repository publication.

### r178 — End-to-end S3 reconciliation
Implemented a read-only source/export/target comparison with strict target inventory, byte-level integrity, explicit failure and CLI. Source writes must be quiesced. No real RGW certification.

## 0.1.0-r177 (2026-10-15)

- Atomically commit or roll back the generic and OCI publication recovery journal transitions within one database session.
- Explicitly roll back dry-run sessions and on verifier errors; add cross-family rollback regression tests.
- Refresh the bilingual operational documentation and manuals.

## 0.1.0-r176
- Added durable exclusive offline recovery drill reporting and offline integrity verification.
- Added anti-symlink, size, canonical-JSON and non-activation controls.
- Retained requirements for independent PostgreSQL/S3/multinode certification.

## 0.1.0-r175
- Harden GitHub Actions OIDC allowlist against unsafe triggers, invalid refs/scopes and incorrect policy types; optional exact event restrictions; add regression tests and bilingual operational documentation.

## 0.1.0-r174
- Add offline repository signer rotation planning, canonical digest validation, overlap/retirement stages, safe CLI and tests. Does not automate private-key handling or certify real APT/RPM clients.


## r173 — Administrative audit operations CLI
The audit lifecycle now has a standalone command (`python -m packsphere.audit_cli`) supporting `stats`, `list`, `export`, and `prune`. Filters include tenant, outcome, and timezone-aware date intervals. CSV export uses exclusive owner-only file creation; audit retention is preview-only unless `--confirm` is supplied. This closes the application-level audit inspection/export/retention workflow, not transactional audit coverage of all application mutations or infrastructure-level guarantees.


## 0.1.0-r172 — Mirror job diagnostics lifecycle (application-level complete)

- `python -m packsphere.mirror_job_reports --root STORAGE list|show|prune` exposes bounded diagnostic inspection and operator-confirmed retention cleanup.
- Read-only operations do not create storage directories. Report reads reject symlinks, nonregular and oversized objects, and detect inode replacement or mutation.
- `prune` previews by default, and `--confirm` explicitly enables removal of eligible stale reports; no active job is stopped or altered.
- This closes the local mirror **diagnostic-report operations** workflow, not distributed locking, artifact publication, or production HA certification.

## PackSphere 0.1.0-r170

r170: offline bundle restore now stages all files before atomic no-overwrite Linux publication; failed extraction does not expose a partial target. Requires renameat2 and final filesystem durability checks.

## 0.1.0-r169 — Billing lifecycle audit completion
All non-fiscal billing mutation paths (draft creation, review, single and batch receipt registration) now fail closed in the database transaction. Receipt failures explicitly roll back the SQL session before propagating, so operators can retry safely without a manual rollback; retry after an audit outage is regression-tested. No external payment verification or fiscal invoicing is claimed.


### r168 — Atomic audit for draft creation and review transitions
Billing draft creation and review transitions persist audit records in the same SQL transaction; audit failure rolls back the business mutation, while idempotent replay does not create new audit records. This does not cover all administrative operations or fiscal billing.

## 0.1.0-r166

- PostgreSQL restore now refuses non-empty or uninspectable destination databases by default; explicit `--allow-existing` override.
- Added coverage for failed checks, non-empty targets and explicit overrides.

## 0.1.0-r165 — Two operational safety workflows

- OCI POSIX upload maintenance: `--dry-run` no longer creates missing lock files, making the preview genuinely read-only. Cleanup still locks candidate uploads before deletion and cannot substitute distributed S3 fencing.
- Post-restore authenticated smoke checks: disable all HTTP redirects so credentials and bearer tokens cannot be forwarded to unintended destinations. Redirect responses are treated as failed checks.
- These two bounded workflows are fully exercised in local tests. Live OCI multi-writer and real recovered deployment checks remain required before production certification.

## 0.1.0-r164
Hardened offline mirror reconciliation metadata reads with O_NOFOLLOW descriptor snapshots, size limits and mutation checks.

## 0.1.0-r163 — Administrative closeout CLI (completed standalone export/verification)

- `python -m packsphere.billing_closeout_cli export TENANT_ID /secure/closeout.json` exports a non-fiscal tenant portfolio under a PostgreSQL repeatable-read read-only transaction, creating an exclusive mode-0600 file.
- `python -m packsphere.billing_closeout_cli verify /secure/closeout.json` checks the canonical digest and record consistency offline without database credentials.
- Outputs are administrative records, not tax invoices, bank payment confirmations, digital signatures, or independently attested snapshots.


## 0.1.0-r162 — POSIX artifact reconciliation (functional scope complete)

Read-only POSIX artifact reconciliation checks tenant isolation, missing and orphan objects, content digests and sizes, unexpected entries, bounded scans and CLI failure status. Uses pinned tenant-directory and object file descriptors, refuses symbolic links/special objects, and detects replacement or mutation while inspecting. Never deletes or repairs artifacts. This closes the local POSIX **reconciliation/diagnostics** workflow at the software level; it does not certify distributed fencing, repair, production storage or database transactions.

## 0.1.0-r161 — 2026-10-15
- Complete standalone PostgreSQL CLI backup/inspect/restore lifecycle with real archive TOC validation, isolated restore target and backwards compatible backup invocation; add regression tests and bilingual operations docs.
- Cross-system DR, physical fencing, commercial payments and live PostgreSQL acceptance remain open.


## 0.1.0-r160 — Administrative billing closeout

Introduced `packsphere.billing_closeout.closeout` and `verify_closeout`: bounded, tenant-isolated paginated portfolio snapshot using a fixed high-water mark, canonical SHA-256 and verification; non-fiscal and no payment-provider assertions. Requires database snapshot isolation for a strictly atomic cross-page point-in-time view.

## 0.1.0-r159
- OCI replica remote publication now checks the current PostgreSQL advisory-lock session and queue lease immediately before and after importing, failing closed when ownership is lost. Remote imports already made visible require operator reconciliation after a post-publication failure.

## 0.1.0-r158
- Fail-closed mirror worker: verify the PostgreSQL advisory-lock backend identity and lock ownership before/after critical work; reject lost heartbeat before publication and final completion.
- Check the same lock before OCI replication and reject heartbeat loss; keep physical fencing and real multinode certification open.

## 0.1.0-r157 (2026-10-15)

- Add explicit PostgreSQL backup restore to a selected database, with custom archive inspection, inode-bound descriptor reading, single-transaction pg_restore, no automatic create/clean/activation and failure quarantine instruction. Cross-system consistency and real database tests remain open.

## 0.1.0-r156 (2026-10-15)

- Add functional online PostgreSQL `pg_dump` custom archive with private output, cleanup on failure, fsync and MVCC snapshot semantics. Does not solve cross-system S3/POSIX consistency or certify infrastructure.

## 0.1.0-r155

- Harden the offline capture local source witness with directory-descriptor traversal, no-follow opens, bounded streaming reads, and mutation detection for every directory.
- Add regression coverage for symlink directories, FIFO special files, nested sources and witness limits.

## 0.1.0-r153

- Add optional local source consistency witness for coordinated offline captures with SHA-256 before/after comparison and refusal of unsafe source objects.
- Add source mutation regression tests; preserve externally fenced offline backup semantics.

## 0.1.0-r142
- Verify cryptographic signatures of every RPM package, not only the final package.


## 0.1.0-r135

- Require matching signer fingerprints across APT detached Release.gpg and inline InRelease signatures, refusing inconsistent metadata before activation.
- Add repository signature consistency regression tests.

## 0.1.0-r130
- Add verified, tenant-scoped, non-fiscal settlement summary of administrative receipt evidence; protect cross-currency sums and evidence integrity.
- Extend CI timeout to 55 minutes and update bilingual manuals.

PackSphere 0.1.0-r129: operator-recorded external receipt evidence with tenant idempotency and integrity verification; CI timeout 50 minutes. Non-fiscal, no payment processing.

## 0.1.0-r127 — Administrative billing audit and deterministic exports
See docs/BILLING_AUDIT_R127_EN.md and docs/BILLING_AUDIT_R127_IT.md. Non-fiscal only; payments remain unsupported.

## 0.1.0-r123 — Persisted non-fiscal administrative billing drafts
Tenant-scoped, idempotent immutable billing draft snapshots, API listing, integrity verification and tests. No fiscal invoice or payments are created.

## 0.1.0-r122 — Tenant-isolated non-fiscal billing previews
Deterministic, read-only period previews with explicit non-fiscal status, decimal tax simulation, canonical SHA-256 integrity verification and authenticated tenant endpoint. No legal invoicing or payments supported.

## 0.1.0-r121 — Generation-bound offline capture and cooperative serialization
Offline capture now supports a fixed external freeze generation token and serializes same-host captures with a symlink-safe advisory lock. All cross-host fencing and online backups remain unverified and incomplete. See docs/COORDINATED_CAPTURE_R121_EN.md.

## 0.1.0-r113
- Bind optional S3 bucket configuration export to offline recovery attestation and staged recovery; reject mismatch and enforce bucket identity at remote preflight.
- Add interruption/tamper regression tests and bilingual recovery guidance. This does not implement atomic online backup, configuration auto-apply or HA fencing.

## 0.1.0-r108
- Resource-scoped PostgreSQL transaction advisory lock for cross-job mirror publications, with fail-closed validation and regression coverage.

## 0.1.0-r105 (2026-10-14)
- Fail-closed post-swap PostgreSQL connectivity and lease revalidation for cooperative mirror publication.
- Preserve already published snapshots after uncertain post-swap failures.
- Regression tests and bilingual operator documentation.
- Physical isolated-writer fencing remains open.

### 0.1.0-r103 — Fail-closed bounded S3 recovery export

S3 downloads are now bounded during transfer by their listed object size; exports in progress or failed are marked incomplete and cannot be verified or restored. Successful exports synchronize directory metadata before completion. Source listing and database quiescence are still operator requirements.

### 0.1.0-r100 — S3 export source consistency guard

S3 export supports `--verify-source-after` to read back and compare the entire source inventory after export, detecting mutations during capture; cyclic listing pagination is rejected. Source writes must still be stopped: this check is not an atomic DB+S3 snapshot.

### r97 — guided staged recovery

New `packsphere-recovery-run` verifies the recovery set, preflights S3 and stages local + optional S3 restore. It does not automatically import PostgreSQL or activate secrets; remaining infrastructure tests required.

## 0.1.0-r94 — Strict S3 disaster recovery destination verification
- Optional strict target verification inventories all tenant blobs in S3, detects unexpected objects, duplicates and pagination cycles; non-destructive, supports CI exit status.
- Full coordinated DB/OCI/S3 backup and physical distributed fencing remain open.

## 0.1.0-r93 — S3 safe conditional recovery

- S3 restore conditional writes, verified resume and read-only target verification; conservative failure on conflicts.

## 0.1.0-r89

- Offline conservative CURRENT/inventory/state reconciliation with SHA-256 verification and explicit writer stop.
- Publication status records exact snapshot identity, and recovery flags operator queue review.
- Five dedicated recovery regression cases, bilingual recovery guides, refreshed manuals.

## 0.1.0-r88 — Unpublished snapshot cleanup on publication rejection

Mirror publication now cleans only the snapshot and inventory created by a rejected transaction; a previously published CURRENT remains unchanged. If CURRENT was already changed before a database commit error, the published files are retained for explicit reconciliation rather than unsafely deleted. PostgreSQL-backed fencing remains cooperative and is not physical fencing.

## 0.1.0-r87 — PostgreSQL publication transaction barrier

- Lock the GlobalJob row and verify the live lease token within a PostgreSQL transaction spanning the mirror CURRENT pointer replacement.
- Fail closed on SQLite workers and expired job leases; use unique fsynced temporary pointer names.
- This cooperative barrier does not guarantee physical fencing on distributed filesystems after database connectivity loss.

## 0.1.0-r86 — Scheduled OCI replication

PostgreSQL-coordinated periodic OCI replica admission to the Global Queue, bounded intervals, duplicate suppression and retry throttling. End-to-end distributed filesystem fencing remains unverified.

PackSphere 0.1.0-r85: verified remote OCI pull/import pipeline and queued administrative execution (operator-configured).

## 0.1.0-r83
- Add verified offline OCI layout import through tenant-authenticated registry API, including SHA-256 graph validation, dry-run and restricted token files.
- Serialize same-name mirror jobs across PostgreSQL workers with session advisory locks; refuse non-PostgreSQL distributed mode.
- Document explicit limits and add regression tests.


### 0.1.0-r82 — mirror source preflight and collision hardening

Five verified mirror security closures: (1) HTTP manifest redirects remain within the configured repository origin and path; (2) WebDAV PROPFIND redirects enforce the same restriction; (3) HTTP manifests are validated fully before any file is yielded for download; (4) file inventories have a 100,000-item bound; and (5) duplicate and file/directory-prefix collisions are refused in HTTP/WebDAV, FTP and S3 inventory processing. These do not constitute distributed fencing or OCI replication.

## 0.1.0-r78 — Verified mirror snapshot inventories and secure remote transfers

PackSphere 0.1.0-r77 — Five mirror hardening closures: HTTP streaming progress, FTP/S3 progress, bounded admin diagnostic downloads, retention cleanup and crash-durable snapshot pointers. Live multi-pod/S3/FTP validation remains open.

PackSphere 0.1.0-r76: mirror job progress counters, protected per-job diagnostic reports and administrative status API.
PackSphere 0.1.0-r75: queued asynchronous mirror execution, administrative job history and retry of failed mirrors.

## 0.1.0-r71 — Post-restore authenticated read-only smoke checks
Added isolated live application validation, health and release checks, authentication, tenant and artifact listing, HTTPS and credential-file safety, regression tests, bilingual operational guides. No destructive operations.

- r68: artistic PackSphere logo/wordmark masthead on all bilingual manual covers; offline disaster recovery bundles optionally embed verified allowlisted non-secret settings JSON and stage it without automatic activation.

## 0.1.0-r66

- Add verified PostgreSQL custom dump inspection and restore to a separate empty DB, fail-closed destination validation and single-transaction import.


### 0.1.0-r63 — Verified offline SQLite backup restoration
- Add `packsphere-backup-restore` verification and safe offline restore to a new SQLite file.
- Enforce catalog SHA-256/size, SQLite integrity checks, no-overwrite destination and fsync.
- Add repeatable restore/corruption regression tests and bilingual restore guidance.

## 0.1.0-r62 — 2026-10-14

- Close category-level starvation in scheduled publication recovery: separate bounded budgets for OCI and generic artifacts, daily alternating odd slots, and explicit budget accounting.
- Add regression coverage, update Kubernetes image references and bilingual operational documentation.
- Tenant fairness and distributed storage consistency remain separate concerns.

## 0.1.0-r61 — 2026-10-14

- Added an end-to-end scheduled POSIX publication recovery worker for generic and OCI journals: bounded scans, safe previews, opt-in verified apply, exit status monitoring, tenant and format filters.
- Integrated Compose service and optional Kubernetes CronJob, bilingual runbooks and regression tests.
- Recovery remains conservative: no S3 backend, metadata reconstruction, deletion or general distributed atomicity.

## 0.1.0-r60
- Publication recovery filters stale intents before pagination so newer rows cannot starve old pending publications.
- Recovery CLI returns exit status 2 for unresolved unsafe or missing objects in both generic and OCI verification modes, enabling reliable monitoring.
- Verified, idempotent recovery retains read-only default and never deletes objects.

## 0.1.0-r57 — OCI publication journal integration

- Persist OCI blob publication intents before POSIX writes for both monolithic and resumable upload finalization.
- Complete durable publication journal transitions after successful publication, preserving prepared intents for conservative recovery on errors.
- Serialize journal preparation before PostgreSQL storage quota reservation to avoid write-lock contention.
- Add HTTP regressions confirming persisted digest, size, and committed state for both OCI upload modes.
- Regenerate bilingual PDF manuals. Limits: S3-native journal, automatic post-crash repair and crash-injection on real infrastructure remain open.

## 0.1.0-r51 — POSIX OCI resumable upload recovery and durable publication

- Restore the last acknowledged upload offset if a client stream fails, is cancelled or exceeds the configured upload limit; fsync rollback metadata before retry.
- Restore acknowledged offset durably when Content-Length or Content-Range disagree with the actual body.
- Fsync the containing blob directory after atomic OCI blob publication, both monolithic and resumable, strengthening rename durability on POSIX filesystems.
- Add recovery regression coverage for truncation, directory synchronization and successful resume after a rejected offset.
- Scope: POSIX OCI publication only. A filesystem/database two-phase commit, distributed S3 fencing, and crash fault-injection on a real multi-pod deployment remain outstanding.

## 0.1.0-r50 — Shared tenant quota admission across generic artifacts and OCI blobs

- Integrate OCI POSIX blob publications (monolithic and resumable) with PostgreSQL storage admission reservations, including expiration-aware quota checks and committed reservation lifecycle.
- Serialize tenant admission through the existing PostgreSQL advisory-lock namespace across OCI and generic uploads; retain POSIX OCI publication locking.
- Aggregate published OCI blob sizes and generic artifact sizes for tenant quota decisions in both upload directions; exclude temporary OCI sessions from published usage.
- Preserve deduplication and do not charge the same repository blob again on repeat uploads.
- Include cross-format admission regressions for quota rejection and exact quota boundaries.
- Update Kubernetes image tags and rebuild bilingual PDF manuals from the r50 metadata.
- Limits: OCI remains POSIX-backed; user-specific OCI publisher attribution, crash-safe distributed storage fencing, and S3-native reservation recovery require additional work.

## 0.1.0-r43 — OCI upload maintenance inventory

- Expose paginated expired OCI upload session inventory for repository publishers, with UUID-based continuation cursor and bounded page sizes.
- Report currently active OCI sessions and their pending bytes alongside expired sessions and reclaimable bytes.
- Validate maintenance inventory page limits and continuation cursor, preserving existing dry-run and lock-protected cleanup.
- Add tests for inventory pagination, invalid cursors, active-session accounting and authorization.
- Rebuild bilingual PDF manuals with the r43 release/build metadata.
- Limitations: POSIX OCI maintenance only, no distributed S3-native cleanup or complete persistent OCI reservations.

## 0.1.0-r42 — OCI expired upload recovery

- Add authenticated per-repository OCI upload maintenance inspection with expired-session counts and reclaimable-byte estimates.
- Add dry-run cleanup and explicit batch-limited cleanup for OCI session files older than 24 hours.
- Recheck session expiry after acquiring a nonblocking upload lock before deleting temporary data; skip active locks, symlinks, malformed session names and nonexistent session files.
- Ensure maintenance is restricted to repository publish-authorized credentials.
- Add authorization, dry-run, cleanup, active session, and invalid batch-limit integration regressions.
- Regenerate all 12 bilingual PDF manuals from r42 release metadata.
- Limitations: filesystem backend only; no distributed/S3-native janitor and no full OCI quota reservation integration yet.

## 0.1.0-r39 — Manual cover layout

- Relocated the PDF cover metadata panel to the top of the page so it does not obscure the application illustration.
- Preserved version, build, creator, email, repository, license and localized release date on all 12 bilingual covers.
- Made the displayed release date derive from the release build identifier, keeping documentation stable across rebuilds.
- Added source-contract regression tests for cover placement and build-driven dating.
- Regenerated and validated all 12 PDF manuals.

## 0.1.0-r38 — OCI streaming and upload session safety

- Add bounded streaming manifest ingestion before JSON parsing.
- Compute file/blob and manifest descriptor SHA-256 in bounded chunks instead of loading entire blobs into memory.
- Reject OCI upload sessions older than 24 hours, including upload control methods.
- Reject malformed or reversed Content-Range intervals without changing the existing uploaded content.
- Refuse serving stored manifest files beyond the configured manifest safety limit.
- Add integration regression tests for expiration, range validation, bounded manifests and large streaming hashes.
- Scope: POSIX OCI implementation; full S3-native publication, storage reservation integration, multi-pod certification remain incomplete.

## 0.1.0-r36 — Audit validation and operational safety

- Validate stored audit settings, pagination and export limits; disallow boolean coercion.
- Normalize network addresses and redact unsafe resource input.
- Validate purge clocks, UTC-aware cutoffs and bounded batch/count inputs.
- Add a parameterized boundary/security regression matrix.

## 0.1.0-r33 — Administrator audit and retention

Added persistent admin-only audit log with paginated search (10/page), 365-day retention, CSV export, manual and scheduled purge, security-conscious route logging, dashboard management, independent maintenance worker, Docker Compose and Kubernetes scheduled purge, PostgreSQL migration, IT/EN documentation and regression tests. This is best-effort logging and not yet tamper-proof or production-certified.

## 0.1.0-r32

- 22 OCI integrity, symlink, quota and publishing safety improvements.
- Added EN/IT security notes and regression tests.

## 0.1.0-r31
- Integrate durable storage reservations into generic uploads with atomic metadata settlement, robust validation and regression tests.
- Harden reservation TTL/idempotency validation and reject expired replays.

## 0.1.0-r28
- Serialize PostgreSQL generic artifact uploads per tenant to avoid concurrent quota oversubscription and duplicate-name races.
- Reject expired worker lease renewals and completions even before recovery.
- Populate dashboard release number from live server metadata.

## 0.1.0-r27
- Added per-claim cryptographic lease fencing tokens and stale-worker rejection.
- Added PostgreSQL migration and regression tests for expired/reclaimed jobs.
- Updated global queue worker to use fenced renew/finalize operations.

## 0.1.0-r22
- Add consistent database snapshots, protected admin backup listing/download/delete, configurable backup storage and retention cleanup.
- Add scheduled one-shot runner, Kubernetes CronJob and Compose backup profile.
- Add checksum-verified authenticated HTTPS backup copy between instances (not active-active HA).
- Add bilingual backup/disaster recovery instructions and regression tests.

## 0.1.0-r19

- Align CI container tags, deployment wizard images and native packaging revisions with VERSION/REVISION.
- Package native Python entrypoint in an isolated venv.
- Add release-contract tests and CI preflight validation.
- Preserve earlier r1–r18 development history.

## 0.1.0-r17
- Verify GPG signatures and pin repository signer fingerprints before activating signed APT/RPM generations.
- Verify SHA-256 snapshot integrity before rollback and publication.
- Reject malformed signing key fingerprints; expose reusable signature verification helpers.
- Include negative signature tests and revised bilingual guidance.

## 0.1.0-r16
- Multi-architecture APT indexes for amd64/arm64 and architecture-independent packages.
- Validate package filenames and reject duplicate names or symlink sources.
- Verify immutable generations with SHA-256 and add dry-run snapshot retention.
- Add repository security and retention regression tests.

## 0.1.0-r15
- Durable outbox retry scheduling, exponential backoff, dead-letter quarantine, explicit tenant-scoped requeue and rollback of failed handler writes.
- PostgreSQL additive upgrade migration and independent worker error handling.

## 0.1.0-r14
- Added tenant-isolated deterministic billing estimates and read-only rate cards (Community, Developer, Team).
- Added APIs `GET /api/billing/plans` and `GET /api/tenants/{slug}/billing/estimate?plan=developer`.
- Calculations use Decimal and an idempotent ledger; no invoices, payment collection, or subscription activation.
- Added tests for tenant separation, repeated requests, access controls and invalid plans.

## 0.1.0-r11
- OCI standard Bearer challenges for authenticated repository requests.
- Atomic idempotent metering ledger and corresponding transactional outbox records.
- Ledger API scoped to the current tenant; no payment or invoicing implemented yet.

## 0.1.0-r4
- Serialize APT/RPM publication using POSIX advisory repository locks.
- Add durable atomic generation-pointer replacement and repository rollback API.
- Add immutable snapshot serving endpoints with long-lived cache headers.
- Add generation activation, traversal and rollback tests.

## 0.1.0-r3 (2026-10-13)
- Add responsive web dashboard with login, tenant and artifact management and basic bilingual headings.
- Add admin user listing, profile, membership and usage event APIs.
- Add publication generation read-only inspection API.
- Add dashboard/API regression tests and refresh feature status.
- Cumulative archive; no GitHub commit performed.

# Changelog

## 0.1.0-r1 (2026-10-13)
- Initial multi-tenant file hosting API, tenant authorization, Argon2 authentication, JWT, storage quota, upload accounting.
- Docker Compose, Kubernetes baseline, CI for Debian/RPM source packaging and container image.
- Bilingual documentation and brand assets.

## 0.1.0-r2 (development)
- Interactive deployment configuration wizard for Docker, Podman, Kubernetes and Linux native.
- Initial administrator credential configuration, password change endpoint, per-tenant public APT/RPM repository adapter prototypes, generation-based publishing.
- New wizard, repository traversal and password rotation tests; bilingual deployment guides.

## 0.1.0-r5
- Added tenant-scoped, cryptographically random API credentials (stored as SHA-256 digests).
- Added configurable expiration, listing and immediate revocation.
- Added CI upload and publish endpoints with scope enforcement and cross-tenant rejection.
- Added regression tests for token lifecycle, isolation and scope enforcement.

## 0.1.0-r6
- Added experimental OCI Distribution endpoints for monolithic SHA-256 blob upload, blob download/HEAD, manifest upload/download/HEAD and tags listing.
- Publishing requires a tenant-scoped CI credential with `publish` scope; image reads are public.
- Added explicit OCI limitations, Italian/English documentation and integration tests.

## 0.1.0-r7 (2026-10-13)
- Added experimental resumable OCI upload sessions (POST, PATCH, PUT) with SHA-256 validation, offset checks, cancellation and status.
- Added advisory file locks for upload-session modification on a shared POSIX filesystem.
- Added regression tests for uploads, mismatched digests, incorrect offsets and cancellation.
- Updated status and bilingual release notes. Production Docker/Podman push remains uncertified.

### 0.1.0-r8 — OCI manifest integrity validation
- Reject manifests referencing missing blobs or child manifests.
- Validate descriptor digests, media types and byte sizes before publishing tags.
- Add regression tests for missing or inconsistent OCI references.
- Release gate: OCI Bearer challenge/token flow, registry privacy and real Docker/Podman push/pull remain pending.

## 0.1.0-r9
- Add OCI per-repository visibility policy, stored with atomic policy updates.
- Enforce authentication for private OCI blobs, manifests and tag listings.
- Add private-registry access regression tests.
- Standard OCI Bearer challenge/token exchange and Docker client conformance remain pending.

## 0.1.0-r10
- Added `/auth/token` HTTP Basic exchange for short-lived (10-minute), repository-scoped OCI Bearer JWTs.
- Enforced issuer, audience, expiration, repository name and pull/push action for authenticated OCI endpoints.
- Added regression tests for private repository scope isolation and push denial using pull-only tokens.
- GitHub OIDC, OCI challenge negotiation, billing ledger and end-to-end Docker/Podman certification remain pending.

## 0.1.0-r12
- Add standalone outbox dispatcher with PostgreSQL row locking (SKIP LOCKED), transactional acknowledgement, and integrity validation against the ledger.
- Add worker processes to Compose and Kubernetes deployment manifests.
- Add tests for retry after simulated process failure, idempotence, and tampered payload rejection.
- Note: dispatch presently validates internal records; it does not calculate invoices or deliver payment events.

### 0.1.0-r13
- Added fail-closed GitHub OIDC issuer/audience/signature and exact trusted workflow policy validation.
- Added a 10-minute ephemeral tenant-scoped CI token exchange for upload or publish.
- Added negative authorization tests and an example GitHub Actions workflow.
- Deferred real GitHub OIDC and signed repository release acceptance testing.

### 0.1.0-r18
- Harden immutable repository snapshot verification: reject untracked files, symlinks, duplicate manifest entries and unsafe relative paths.
- Require each tracked file to exist and match its SHA-256 checksum before snapshot rollback.
- Add regression tests for manifest tampering and incomplete snapshots.

### 0.1.0-r20 — Pluggable tenant artifact storage
- Added POSIX content-addressed artifact storage for local, NFS and CephFS mounts.
- Added S3/Ceph RGW adapter for generic artifacts with per-tenant keys, SHA-256 checks on download and optional SSE.
- Added backend-aware deployment wizard settings, RWX StorageClass support and bilingual storage guides.
- Added storage isolation, integrity, S3 mocked round-trip and backend-selection tests.
- Known limitation: OCI and APT/RPM metadata still require POSIX storage; direct S3-native registry/index publication is not complete.

### 0.1.0-r21 — Read-only WebDAV remote repository mounts

- Dedicated expiring and revocable user WebDAV credentials; Basic/Bearer token authorization with per-request membership enforcement.
- Read-only virtual mount root exposing authorized tenant generic files and POSIX repository trees.
- Administrator-selected tenant/project allowlists and 1000-entry directory cap.
- WebDAV PROPFIND Depth 0/1, GET/HEAD/OPTIONS and explicit write-method denial.
- Integration tests and rclone configuration guides in Italian and English.


### 0.1.0-r23 — Global job admission and upload/quotas
Global queue framework with PostgreSQL admission locking and default concurrency 4 (existing synchronous endpoints are not yet enqueued); persistent admin-controlled upload limit 500 MiB, user default quota 5 GiB (admin unlimited), Ingress 1500 MiB configurable via wizard. Existing DBs: run migrations/0003_jobs_quotas_limits.sql.

- r24: Durable global queue leases and renewal, stale-worker recovery, bounded retries, administrator retry API, PostgreSQL migration and test coverage.

## 0.1.0-r25 — Kubernetes deployment granularity
- Wizard-generated Kustomize resources (individual namespace, PVC, deployments, service, ingress, backup CronJob and private bootstrap secret).
- NGINX, HAProxy Tech and disabled ingress modes; current `spec.ingressClassName` plus optional legacy class annotations.
- Per-workload node selectors for API, outbox worker, global queue and backup CronJob.
- Explicit HAProxy upload-body limit caveat; controller enforcement must be configured externally.
- Tests for ingress variants, selectors and generated manifest file structure.

## 0.1.0-r26
- Optional Kubernetes Ingress TLS Secret with controller default fallback for NGINX/HAProxy.
- Approved photographic PackSphere cover artwork integrated into bilingual PDF manuals.
- Wizard regression tests for explicit TLS secrets and controller-managed certificates.

## 0.1.0-r29
- Serialize OCI blob commits across repositories in a tenant via shared POSIX lock.
- Enforce a tenant-wide OCI blob quota for monolithic and resumable uploads.
- Correct unlimited tenant quotas and exclude temporary uploads from published blob usage.
- Add tests for shared quotas, duplicate digests, and resumable completion.

## 0.1.0-r30
- Add durable SQL storage reservation records, PostgreSQL per-tenant advisory locking, tenant/user quota evaluation, expiry and idempotency.
- Introduce reservation admission, list, statistics, commit, cancel and administrator cleanup REST endpoints.
- Reject invalid sizes, keys, TTLs, cross-tenant references, expired commits and illegal state transitions.
- Add indexed PostgreSQL migration `0006_storage_reservations.sql` and isolated SQLite regression tests.
- Important: reservation API is an integration foundation, NOT YET wired into all existing generic/OCI/S3 upload paths; combined charging remains unfinished.


### 0.1.0-r34 — Audit purge improvements
Retention (default 365 days) and page size (default 10) are administrator-configurable. Administrators can preview and purge by configured retention, explicit timezone-aware UTC cutoff, or retaining the newest N records. Deletion is bounded per batch and does not modify automatic retention settings. / Retention e paginazione configurabili; purge manuale per data o mantenendo gli ultimi N record, con anteprima.

## 0.1.0-r35
- Hardened audit resource normalization against credential-like path segments, query strings and fragments.
- Validated administrative audit outcome, action length, search length and timezone-aware date intervals across listing, export and summary endpoints.
- Added administrator-only audit outcome summary and 117 parameterized malicious-input regression cases.
- Commit subject for the first repository commit now covers the cumulative PackSphere foundation, not only this revision.

## 0.1.0-r37 — professional, source-derived documentation
- Rebuilt all twelve English and Italian role-specific PDF manuals with substantive instructions, operational examples, live-code API route indexes, role-specific reference sections and an architectural schematic.
- Added a navigable per-document table of contents and distinct photographic cover layouts with dynamic revision, build, creator, email, release date, GitHub repository and license.
- Added reproducible `scripts/build_manuals.py`, release metadata checks, bilingual authoring documentation and automated PDF consistency tests.
- Removed dependence on outdated r1/r2-only introductory PDFs. Live UI snapshots remain outstanding until captured on an actual deployed test system; diagrams are labeled schematics.

## 0.1.0-r40
- Harden OCI repository visibility policy reads against symbolic links.
- Reject corrupted immutable blobs and manifests during publication rather than reusing damaged objects.
- Validate manifest content-type consistency with declared mediaType and reject boolean schemaVersion values.
- Add OCI tag listing cursor pagination (`n`, `last`) and standards-style next-page Link headers, including request validation.
- Reject symbolic-link upload lock files and symbolic-link upload session directories.
- Distinguish immutable digest-manifest cache policy from mutable tag lookups; validate stored manifest media types.
- Add targeted end-to-end regressions for tag pagination and descriptor content-type validation.
- Rebuild versioned bilingual documentation from the current release metadata.

## 0.1.0-r41
- Reject OCI repository directory symlinks and symbolic-link tenant quota locks to reduce out-of-root writes.
- Reject symbolic-link tag directories rather than silently returning empty listings.
- Validate resumable upload Content-Length against remaining capacity and reject mismatched streamed lengths with rollback of that chunk.
- Validate stored manifest schema version on reads; handle symbolic-link manifest pointers before existence checks.
- Centralize the manifest descriptor count safety limit.
- Add OCI end-to-end regressions for tag directory protection, invalid range rollback and malformed manifests.
- Keep OCI S3-native publication, unified storage admission and distributed fencing as outstanding production blockers.

## 0.1.0-r44 — Automated OCI stale-upload maintenance
- Added independent `packsphere-oci-maintenance` CLI with dry-run, one-shot, bounded scans, adjustable age and daily intervals.
- Scans tenant/repository uploads on shared POSIX storage, validates UUIDs and paths, ignores symlinks, respects active upload locks, rechecks mtime and inode before removing expired parts, and reports storage reclaimed.
- Added Docker Compose maintenance service, Kubernetes CronJob example, English and Italian instructions, and nine dedicated tests.
- Limitations: no S3-native cleanup, no distributed lease for remote object stores and no production multi-pod certification.

## 0.1.0-r45 — Scoped, budgeted OCI recovery

- OCI maintenance can scope cleanup to an individual tenant ID and/or repository, preventing unrelated tenant uploads from being affected.
- A byte budget caps cleanup within one pass and produces budget-exceeded and skipped-candidate counters.
- The worker checks file identity and age using a non-symlink-following file descriptor before unlinking; active and replaced uploads remain protected.
- Validate tenant/repository names, byte limits, boolean dry-run controls and finite timestamps.
- Expose `--tenant-id`, `--repository` and `--max-reclaim-mib` in the CLI.
- Added focused regressions for scope isolation, budget enforcement, dry-run safety, invalid inputs and compatibility.

## 0.1.0-r46
- Add publisher-authenticated, bounded OCI blob-integrity inventory endpoint with SHA-256 verification, pagination and unsafe-file detection.
- Add regression test for repository isolation, authorization, cursor/limit validation and integrity results.
- Pending: complete database-backed OCI reservations, cross-format accounting, S3-native registry and external fencing. This cycle does not meet 101 independent functional changes.

## 0.1.0-r47
- Add publisher-protected, paginated OCI tag pointer integrity inspection, validating digest format, manifest presence, content size and SHA-256 checksum.
- Detect symbolic-link pointers and unsafe manifest directories, unreadable pointers, corrupt or oversized manifests without modifying registry contents.
- Validate pagination input and return a bounded count of broken references for read-only reconciliation diagnostics.
- Add focused API regression coverage; database-backed OCI admission, S3-native registry and distributed reconciliation remain pending.

## 0.1.0-r48
- Added publisher-restricted OCI repository metadata overview with per-kind object counts, size accounting, unsafe-entry reporting, and explicit checksum verification status. Full S3-native accounting and durable OCI reservations remain open.

## 0.1.0-r49
- Closed the POSIX OCI scheduled stale-upload cleanup lifecycle: safe preview, lock-aware deletion, active-session preservation, idempotent subsequent sweep and error signaling to CronJobs.
- Updated Kubernetes image references for the API, worker and maintenance workloads; release validation now rejects stale image tags in deployment manifests.
- Added end-to-end POSIX maintenance and image coherence regression tests. S3-native distributed maintenance remains separate and unsupported.

## 0.1.0-r52
- Complete bounded orphaned OCI monolithic staging-file recovery on POSIX storage.
- Monolithic upload writers now hold advisory locks against maintenance deletion.
- Add `--staging` to the OCI maintenance worker with preview, age filters, tenant/repository filters, budget limits, and structured logs.
- Protect published blobs, recent uploads, symlinks and in-flight locked writers; add focused regression tests.

## 0.1.0-r53
- End-to-end scheduled expiration of abandoned PostgreSQL storage reservations: bounded, tenant-serialized cleanup with CLI, dry-run, tenant filtering, detailed JSON counters, Docker Compose service and Kubernetes CronJob.
- Verified active holds remain untouched, preview does not mutate storage, and repeated cleanup is idempotent; this worker does not reconcile committed files or repair filesystem/database transactions.

## 0.1.0-r54
- Add read-only POSIX artifact reconciliation with tenant-scoped object inventory, orphan identification, missing metadata references, content SHA-256 validation, size mismatches, symlink detection and safe bounded scans.
- Provide `packsphere-reconcile --tenant-id N` with JSON reporting and nonzero exit status on anomalies. No destructive automatic repair: PostgreSQL/storage cross-system atomic recovery remains open.
- Add regression coverage for orphan, missing, corrupt, unsafe, healthy and bounded scans.

## 0.1.0-r55
- Add durable per-tenant publication intent journal with idempotency, validated lifecycle transitions and database migration 0008.
- Add read-only POSIX recovery inspection with age, limit and tenant filters; never automatically remove suspected orphan objects.
- Add CLI `packsphere-publication-recovery` and regression tests for transitions, tenant isolation, crash candidates and unsafe paths.
- The journal API is a reusable foundation; existing upload endpoints have **not** yet been migrated to create intents before external writes. Automated transactional repair remains open.

## 0.1.0-r56
- Integrate durable publication intent journaling into authenticated and CI generic artifact upload endpoints on POSIX storage.
- Commit prepared intents before external storage writes; re-acquire PostgreSQL tenant lock and re-check artifact name and tenant quota after the commit boundary.
- Commit usage, artifact metadata and terminal publication intent together; preserve incomplete intents for conservative recovery inspection.
- Add end-to-end HTTP regression tests verifying committed journal records, digest and size for user and CI uploads.
- S3-native and OCI publication journaling, plus automatic cross-system transactional repair, remain open.

## 0.1.0-r58
- Added conservative verified recovery of interrupted generic POSIX artifact publications: requires matching database metadata plus regular-file, byte-length and SHA-256 verification; never deletes or recreates payloads.
- Added dry-run inspection and `--apply-verified` for publication recovery, row locking on PostgreSQL, and explicit exclusion of ambiguous OCI publications.
- Added regression tests for metadata absence, corrupted objects, idempotent recovery, age constraints and tenant-safe verification.

## 0.1.0-r59
- Persist exact OCI repository identity on publication intents (`0009_oci_publication_repository.sql`).
- Add conservative `packsphere-publication-recovery --oci --dry-run` and `--oci --apply-verified`, verifying regular files, SHA-256, size and tenant/repository scope before confirming existing publication records.
- Preserve legacy OCI journal rows without repository metadata for manual inspection; no deletions or metadata synthesis.


## r65 — Verified POSIX artifact snapshots
`packsphere-artifact-snapshot` creates, verifies and safely restores artifacts to a new directory. Offline, POSIX-only, NOT a coordinated PostgreSQL+storage disaster-recovery bundle.


## r66 — Offline coordinated recovery bundle
New `packsphere-offline-bundle` creates, verifies and stages a combined database dump + POSIX artifacts under an operator-enforced write freeze. PostgreSQL import, S3 and live snapshot atomicity remain out of scope.


## 0.1.0-r67 — Verified offline PostgreSQL bundle restore

Bundle restore can optionally stage POSIX artifacts and import a custom PostgreSQL dump into a separate empty database, with explicit source identity checks, verification, and single-transaction restore. Real PostgreSQL validation remains required.

## 0.1.0-r69
- Optional authenticated AES-256-GCM encrypted secret snapshots in quiesced offline bundles, with scrypt key derivation, secured passphrase files, staged encrypted restore and explicit no-overwrite decryption.
- Added regression tests, bilingual recovery guidance and refreshed PDF manuals.

### 0.1.0-r70
- Add non-destructive staged recovery preflight with database/artifact/configuration checks and explicit activation checklist.
- Add explicit copy of allowlisted configuration to a new file with exclusive creation and 0600 permissions.
- Add post-restore validation regressions and regenerate bilingual manuals.

## 0.1.0-r72
- Initial scheduled remote file-level mirror engine: HTTP(S) with checksum manifest, WebDAV(S), FTP(S), S3, rsync and SCP; safe staging, atomic snapshot switch, dry-run, intervals, size budgets, Compose profile and optional Kubernetes CronJob.
- Added bilingual mirroring documentation and tests. Native tenant repository publishing and web administration remain open.

## 0.1.0-r73 — 2026-10-14
- Persist successful mirror scheduling state across service restarts, with failure-safe last-success updates.
- Add administrator offline mirror status CLI and atomic, fsynced state persistence.
- Add configurable completed-snapshot retention (default 3, configurable 1–1000) while preserving the CURRENT snapshot.
- Add regression tests for retention, state persistence, corrupted state and invalid settings.
- Update bilingual mirroring documentation and all PDF manuals.
- The mirror engine remains separate from the authenticated web dashboard and tenant publishing pipeline; external protocol adapters require live verification.

## 0.1.0-r74
- Added administrator-only persistent mirror definitions API and manual dry-run/synchronization endpoint.
- Added dashboard controls to inspect mirror state, edit JSON definitions and start a selected mirror.
- Validated definitions, forbidden inline credentials, and atomically persisted admin configuration with restricted permissions.
- Updated bilingual mirror operator guidance and release metadata.


PackSphere r78: mirror snapshots now include SHA-256 inventories; `packsphere-mirror --config ... --root ... --verify-current` checks CURRENT, source redirects are restricted, S3 destination duplicates are refused, and inventory retention follows snapshots.

## r79 — Tenant mirror access and publication lease guard
Authenticated read-only tenant mirror listing, inventory and downloads; pre-publication lease renewal required by queue worker. Multi-node fencing and deployment verification remain pending.


### 0.1.0-r80 — read-only APT/RPM native mirror endpoints
Verified tenant-bound APT/RPM mirror read-only GET/HEAD endpoints with scoped service-token authentication; native apt/dnf can use upstream metadata as-is. Remote transfer and repository signing are not changed.

### 0.1.0-r82 — verified incremental HTTP mirrors and final lease barrier
- Reuse unchanged HTTP/HTTPS artifacts exclusively from a previously SHA-256 verified local snapshot; re-hash bytes while copying and fail if files changed during reuse.
- Fall back to remote downloads when existing snapshot validation fails or source SHA-256 metadata is missing.
- Preserve dry-run transfer behavior and logical snapshot byte-budget checks even when data can be reused.
- Recheck queue lease at the final CURRENT publication barrier after inventory verification and disk synchronization.
- Add five focused regression tests and update bilingual mirroring procedures/manuals.

## 0.1.0-r84
- Added verified remote OCI pull to a fresh layout, with digest verification, bounded total transfer, HTTPS-only origins, redirect rejection and credential-file checks.
- Added bilingual operations guidance and integrated the topic into manuals.
- Remote OCI pulls remain operator-invoked; scheduled registry-to-registry replication and full distributed fencing require further implementation and real infrastructure tests.


## r90 – Full mirror integrity audit

Added `packsphere-mirror-audit` for non-destructive fleet-wide verification, safe JSON reports and CI exit codes. Physical fencing, S3 disaster recovery, signature completion, billing and live multi-node tests remain open.

## 0.1.0-r91
- Add offline checksummed S3/Ceph RGW tenant blob export and verification, with bounded inventory and fail-closed namespace validation. Remote restore remains open.
\n## 0.1.0-r93\n- Added offline S3 export-to-source inventory and full SHA-256 revalidation, including strict pagination checks; read-only verification for quiesced DR backups.\n
## 0.1.0-r96 — offline recovery set attestation
- Add `packsphere-recovery-set create/verify` to bind an operator-quiesced database/POSIX bundle with a verified offline S3 export by digest and exact inventory.
- Refuse changes to either component, unexpected files, preexisting attestation targets and unsafe source files. Write the attestation atomically with restrictive permissions.
- This is an offline consistency *attestation* and **not** an online atomic S3/PostgreSQL snapshot or a proof that writers were stopped.

### 0.1.0-r96
- Add non-destructive preflight for coordinated offline DB/POSIX + S3 recovery sets, validating the attestation and classifying destination restore/resume/verify status.

### 0.1.0-r98 — coordinated offline PostgreSQL import (operator-controlled)
The recovery-run CLI supports --postgres-source and --postgres-destination together, importing the verified PostgreSQL dump into an existing empty separate database after local verification and S3 preflight, before optional S3 transfer. Import does not activate secrets/configuration. A remote S3 failure can occur after database import; inspect the retained staging and rerun S3 recovery explicitly. Writes must remain quiesced. This does not provide atomic recovery or physical fencing.

## 0.1.0-r99 — verified resume of coordinated offline recovery
An interrupted S3 restore can now resume using its existing local staged directory only when a persisted, checksummed checkpoint matches the verified recovery set. No automatic PostgreSQL reimport or credentials activation occurs. This does not provide online atomic backup or physical distributed fencing.

### 0.1.0-r103 — bounded S3 remote verification
- Enforce manifest-declared object byte ceilings while receiving remote verification streams in restore resume, preflight, verify-source and verify-target; reject oversized/short bodies before accepting digests.

### 0.1.0-r103 — streaming S3 verification
- Replace temporary-file staging during source, target and resumed S3 verification with bounded incremental SHA-256 hashing, avoiding disk consumption proportional to object size.

### 0.1.0-r104
- Added opt-in whole-bucket S3 export (`--all-namespaces`) with a versioned manifest, full-content SHA-256 integrity verification, conditional restore/resume, strict destination checks, safe paths, and legacy export compatibility. Full-bucket export requires writer quiescence and excludes S3 bucket policy/ACL/metadata restoration.

## 0.1.0-r106 — publication recovery fail-closed gate
- Refuse new mirror publications when CURRENT and verified state.json disagree or the state is missing.
- Keep CURRENT directory durability within the database lease barrier.
- Add offline reconciliation / subsequent publish regression tests.
- Update bilingual disaster recovery operator instructions and regenerate 12 manuals.
- Physical isolation fencing, full online backup coherence, S3 bucket configuration restore, billing settlement and production interoperability tests remain open.

### 0.1.0-r107 — durable mirror publication intent
- Persist a write-ahead publication intent before exposing CURRENT; block subsequent writers while the intent is unresolved, even if state.json matches CURRENT.
- Remove intent only after persisted publication state; reconcile with an explicit writers-stopped acknowledgement.
- Preserve uncertainty after interrupted publication; add crash-window regression tests. This is *not* physical fencing of isolated CephFS/NFS clients.


## 0.1.0-r114 — Recovery readiness
Read-only, fail-closed offline recovery readiness gate; checks attested staged data and requires explicit operator evidence. No automatic activation. See docs/RECOVERY_READINESS_R114_EN.md.


PackSphere 0.1.0-r119: local fail-fast recovery staging exclusion using inode-stable, mode 0600 flock locks; see docs/RECOVERY_EXCLUSION_R119_EN.md and docs/RECOVERY_EXCLUSION_R119_IT.md. This does not provide multi-node fencing or online backup consistency.


## 0.1.0-r120 — Coordinated capture attestation hardening
The coordinator now requires a positive attestation verification, durable attestation-directory synchronization, final freeze validation and fail-closed cleanup. This is not online backup or physical distributed fencing. See docs/COORDINATED_CAPTURE_R120_EN.md.


### 0.1.0-r126: tenant billing draft review
See docs/BILLING_REVIEW_R126_EN.md and docs/BILLING_REVIEW_R126_IT.md for immutable non-fiscal review workflow, digest-checked event history and optimistic concurrency.

## 0.1.0-r128
- Add tenant-authorized deterministic, non-fiscal administrative JSON export for reviewed billing drafts.
- Bind the export to the immutable draft checksum and review-chain digest; fail closed for voided or altered documents.
- Add focused regression tests and Italian/English operating documentation.

## 0.1.0-r131
- Added tenant-scoped, integrity-checked administrative settlement portfolio, stable watermark pagination and page totals; no fiscal/payment claims.
- Raised CI job timeout to 60 minutes. Updated bilingual administration documentation and manual sources.

## 0.1.0-r132
- Atomic tenant-scoped external receipt batch with idempotent replay and optimistic review precondition.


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

## 0.1.0-r144
- Freeze approved RPM public-key bytes in a private per-verification snapshot; reject unsafe/empty/oversized inputs; prevent key replacement between GPG inspection and RPM import.
- Add regression tests for key substitution and invalid key size; update bilingual security notes and manuals.

### r145 — isolated APT signature trust / verifica APT isolata
When a repository signer policy is configured, APT signature verification uses only pinned operator-provided public keys from `PACKSPHERE_APT_TRUSTED_KEY_DIR` in a temporary GnuPG home; missing, unsafe, duplicate, revoked or unexpected keys cause rejection. / Con policy di firma configurata, la verifica APT utilizza esclusivamente le chiavi pubbliche autorizzate in un ambiente GnuPG temporaneo; chiavi mancanti, insicure, duplicate o revocate causano il rifiuto. This does not complete transactional audit or production certification.

## 0.1.0-r146
- Added a fail-closed, read-only cross-domain production evidence gate for repository security, DR and HA/billing, with deterministic assessment SHA-256 and CLI exit statuses.
- Added targeted gate tests and bilingual operator notes. No production certification claimed.

## 0.1.0-r147
- Optional report-byte verification for production admission evidence; rejects missing, altered, symlinked and oversized report files.

## 0.1.0-r148
- Strict evidence admission mode requiring report-byte verification, and normalized duplicate signer rejection.
- Added security regression tests and bilingual documentation. No macroarea declared complete.

## 0.1.0-r149
- Optional explicit S3 bucket configuration apply in attested recovery, after independently verified object restoration; preview-only by default.


PackSphere 0.1.0-r150: S3 configuration remote postcheck and conservative idempotent resume; no automated activation.

## 0.1.0-r151
- Add opt-in restoration of attested absent reversible bucket settings, including remote deletion and mandatory postcheck through the coordinated recovery pipeline.
- Represent empty versioning configurations as absent during S3 configuration capture.
- Preserve fail-closed handling for non-reversible settings and partial remote failures; add regression tests and bilingual guidance.

## 0.1.0-r152
- Optional HMAC-SHA256 authentication of the complete production evidence manifest with a separately provisioned protected key, fail-closed signature validation and test coverage.
- Bilingual operational documentation. This is not production certification; major outstanding requirements remain open.

## 0.1.0-r154
- Persist an fsynced `.capture-incomplete` sentinel before coordinated offline export; remove and fsync it only after independent attestation verification and the final freeze-generation check.
- Retain sentinel and invalidate attestations on failure, and handle concurrent destination creation safely.
- Add integrated crash/failure regression tests and updated bilingual recovery guidance.
- This does not provide online PostgreSQL/S3 atomic snapshots, writer fencing or production certification.


## 0.1.0-r167 — Transactional receipt audit
Billing receipt creation and batch insertion now write an audit record in the same database transaction. Failure to persist the audit record aborts receipt writes (fail-closed); idempotent replays do not duplicate audit events. Audit event() supports commit=False for transaction owners. External payment verification and tax invoicing remain out of scope.

## 0.1.0-r171
- Add complete administrative outbox CLI: stats, dispatch, tenant-scoped dead-letter inspection and confirmed requeue, with tests.

## 0.1.0-r185
- HA queue row locking for renew/finish and skip-locked expired recovery.
- Offline DR HMAC-SHA256 authenticated recovery set with strict verification and preflight.
- Namespaced publication transaction locks to prevent conflict with mirror session locks.
- Targeted regression tests; physical fencing and multinode certification still open.

## 0.1.0-r187
- Fail-closed queue admission validation: rejects malformed/unsafe server concurrency settings and releases admission locks on failure.
- Adds queue concurrency bounds (1–1024) and admission regression coverage.

## 0.1.0-r190 (2026-10-16)
- HA: queued jobs already at the maximum retry count are atomically marked failed under queue admission, without issuing another lease; later jobs remain eligible.
- Added regression tests for exhausted queued jobs and queue progress.


### 0.1.0-r191 — Mirror release ownership
Mirror advisory lock release now verifies PostgreSQL ownership, fails closed on a false unlock result, rolls back on error, and never unlocks an invalidated connection. This does not provide physical CephFS/NFS fencing.


### r193: advisory lock release hardening
Failed PostgreSQL unlock or commit now invalidates the session rather than returning an uncertain backend to the pool. PID-lookup cleanup treats a false unlock as unsafe. Physical storage fencing remains outstanding.

## r194 — Authenticated backup catalogs

The r194 backup catalog HMAC authentication binds inventory entries to a separately provisioned secret, and `backup_integrity --catalog-key-file` refuses unsigned or modified inventory data. This is an offline DR integrity improvement, not coherent PostgreSQL/POSIX/S3 snapshots or physical fencing.

### 0.1.0-r196 (2026-10-16)
- Pinned descriptor-backed inventory of local DR backups; rejected symlinked backup root/entries, file changes, directory changes and root swaps during scan.
- Added four regression tests for stable scan, symlinks and root replacement; no changes to the public backup catalog format.

### r199 — Recovery checkpoint safety

## r202
Pinned offline recovery-set verification: descriptor-stable digest and attestation reads, strict top-level schema, bounded reads and adversarial regression coverage.

### 0.1.0-r210
- Add read-only recovery source and destination preflight CLI (`--preflight-only`), rejecting mutating arguments and pre-existing local/S3 destinations.
- Add regression tests for non-mutating operation and CLI exclusions.

### 0.1.0-r210
- Validate billing closeout arithmetic and nested settlement integrity even for rehashed inputs.
- Reject unsafe linked or concurrently mutated closeout exports and extend adversarial tests.

- r212: Add bounded, tenant-scoped, read-only billing portfolio snapshot with aggregated totals, page digests, API access, and tampering tests.

- r213: Add self-contained portfolio evidence export and offline verification with scoped multi-page integrity checking.

### 0.1.0-r214
- Added portable authenticated billing portfolio evidence export and offline verification CLI.
- Domain-separated HMAC-SHA256 signatures, fail-closed verification and safe file/key handling.
- Repeatable-read PostgreSQL export transaction, bounded file output and adversarial tests.

### 0.1.0-r217 — fail-closed mirror fencing verification
- Invalidate PostgreSQL sessions after a fencing PID mismatch, advisory-lock disappearance, or verification query error, preventing reuse of an uncertain pooled connection.
- Add regression tests for PostgreSQL backend replacement, advisory-lock loss, and verification failure.
- No physical multi-node failover or split-brain certification is implied.

### 0.1.0-r218 — batched OCI replica admission
- Eliminate repeated global-job history queries per configured replica.
- Preserve PostgreSQL transaction advisory lock, pending-job exclusion and interval throttling.
- Ignore malformed and dry-run historical job payloads safely; add regression tests.


### 0.1.0-r219 — OCI replica schedule reconciliation
Use only the latest non-dry-run job to decide whether a replica is pending; historical queued/running jobs cannot indefinitely suppress a replica after a newer terminal attempt. Tests cover both historical and current pending jobs. Multinode failover remains unverified.

### 0.1.0-r220 — Safer OCI replica scheduling

Scheduler now rejects invalid job names, fails closed for unknown last-job states and requires timezone-aware scheduling timestamps; this prevents ambiguous admission decisions.

### 0.1.0-r224
- Require definition fingerprint for scheduled OCI jobs and revalidate the definition after downloading, before remote publication.

## 0.1.0-r231
- Enforce strict ledger event identity and payload schema on transactional outbox dispatch.
- Reject duplicate JSON fields and integer/boolean confusion before acknowledgement.
- Bound exponential retry calculation for anomalously large retry counters.
- Align package revision metadata and Kubernetes image tags; add adversarial outbox tests.

## r235
- Multi-page audit evidence archive with fixed watermark, optional HMAC authentication and offline continuity checks.

### 0.1.0-r237
- Complete bounded multi-file audit evidence archival with HMAC-authenticated manifest, per-page digests, secure reads, cursor continuity validation and strict membership checks.
- Add `audit_cli export-bundle` and `verify-bundle` for histories exceeding the previous 8 MiB single-file cap.

## r242
- Harden OCI layout verification and importer manifest parsing, reject ambiguous JSON, unsafe inode links and mutations.
- Add adversarial offline verification regression tests.

### 0.1.0-r243
- Close the non-fiscal invoice preview semantic verification workflow: independently recalculate line rates, usage amounts, taxes, and totals, enforce a strict schema, validate UTC-aware periods, and reject recomputed-digest forgeries. This does not authenticate usage provenance or provide fiscal invoicing.

### r244 — Immutable non-fiscal draft lifecycle

The tenant-scoped draft list now supports `after_id`, `through_id` and `limit` (1–500), providing stable, bounded cursor pagination. `GET /api/tenants/{slug}/billing/drafts/{draft_id}` retrieves one stored immutable preview and returns 404 if absent or from another tenant. Both routes verify stored document integrity on read. Previews remain non-payable and non-fiscal. No changes to existing stored records or schema are required.

### r245 — PostgreSQL recovery content evidence
Read-only REPEATABLE READ logical row digests on four core tables, signed reference HMAC, offline destination comparison, strict allowlist and fail-closed mismatch handling. This does not perform or certify atomic POSIX/S3 recovery; a quiesced source and real PostgreSQL validation remain required.

### r246 — Complete PostgreSQL logical recovery evidence
The PostgreSQL DR evidence CLI supports `capture --all-tables` for all public application tables with authenticated full-inventory comparison and automatic rejection of missing/extra tables. Previous four-table v1 evidence remains supported. Source capture requires writer quiescence; neither POSIX/S3 consistency nor external failover is certified.

## 0.1.0-r247
- Add backward-compatible authenticated PostgreSQL recovery evidence v3 including column definitions and public sequence metadata/state alongside full table contents.
- Add `--include-schema` capture CLI option; compare rejects missing/extra columns or sequences; retain v1/v2 support.
- Add schema tampering and drift regression tests.

### 0.1.0-r251
- Scheduled backup worker: interruptible waiting and graceful SIGTERM/SIGINT drain after the in-progress backup/replication/cleanup cycle, configurable one-shot and explicit engine disposal.
- Audit retention worker: interruptible waiting, graceful drain and cleanup, validated interval and explicit per-cycle reporting.
- Added worker lifecycle regression tests; no distributed leader election/fencing is implied by the change.

## 0.1.0-r251
- Graceful SIGTERM/SIGINT drain for periodic OCI upload cleanup and repository mirroring; interruptible polling and signal-handler restoration.
- Lifecycle regression tests for both workflows.

## r256
- Cover all API mutation routes with durable audit preflight, excluding dedicated login/logout events.
- Require independently verified PostgreSQL primary status and affirmative content equivalence verdicts for DR acceptance.

- r262: Extend transaction-bound audit to reservations, tenant membership, credentials, user/tenant creation and administrative retry; add HTTP regression tests.
