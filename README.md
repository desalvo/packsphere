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

## PackSphere 0.1.0-r329

All 13 jobs passed on [ca95f7c](https://github.com/desalvo/packsphere/actions/runs/51614273500) including RC qualification. 1758 general tests passed at 79.36% coverage. The 13 environment-specific cases ran in the dedicated jobs. The three Gitleaks scans returned no matches. [RC evidence](docs/validation/r329/RESULTS.md)

**Documentation:** [12 complete PDF manuals (Italian / English)](docs/MANUALS.md) · [User guide IT](docs/PackSphere-USER-IT.pdf) · [Administrator guide IT](docs/PackSphere-ADMIN-IT.pdf) · [Deployment guide IT](docs/PackSphere-DEPLOYMENT-IT.pdf) · [Developer guide EN](docs/PackSphere-DEVELOPER-EN.pdf)

The `docs/.pdf-parts/` directory holds internal reconstruction fragments only. All full PDF manuals are directly available in `docs/`.

The rc channel now requires [RC qualification](docs/RC.md) on the exact commit. Check the CI job and package digests before installation. Virtual HA and simulated commerce remain the agreed scope. See the [upgrade notes](docs/OPERATIONS_R329_EN.md). GitHub `main` is the authoritative source; see [AI-independent handoff](HANDOFF.md).

## PackSphere 0.1.0-r328 · 24 December 2026

**Early channel.** r328 adds file and OCI lifecycle, authenticated streaming replication, SFTP and DAV virtual access, user and credential revocation, shared job admission, audit, capture guards, HA templates, bilingual administration and an isolated subscription and invoice simulator.

Review [upgrade steps](docs/OPERATIONS_R328_EN.md), [console workflows](docs/UI_FEATURES_EN.md), [storage rules](docs/FILE_LIFECYCLE.md), [registry support](docs/OCI_LIFECYCLE.md), [sandbox contract](docs/COMMERCIAL_SANDBOX.md) and [validation](docs/validation/r328/RESULTS.md). Before upgrading r327, stop writers and verify the backup. Set PACKSPHERE_DATABASE_URL. Review `python scripts/migrate_postgres.py` and add `--apply` to install migrations 0014–0016. Check that the plan is empty before restarting all services at the same revision.

The commercial lab uses simulated EUR amounts and NON_FISCAL documents only. No live payments, outgoing callbacks or fiscal submission. S3 covers generic files and backups. OCI and repositories require POSIX. The [virtual HA lab](tests/lab/virtual/README.md) satisfies the HA criteria for both RC and production. Physical host and power tests are optional. See the [site recovery drill](docs/SITE_RECOVERY.md), [OCI checks](docs/OCI_LIFECYCLE.md) and [native upgrade matrix](docs/NATIVE_UPGRADES.md) for the scope of the isolated CI labs. [All three checks passed on `049eb45`](docs/validation/r328/RESULTS.md). Earlier entries below preserve prior checkpoints.

## PackSphere 0.1.0-r327 · 24 December 2026

**Early channel.** Review [upgrade and readiness](docs/OPERATIONS_R327_EN.md), [quota attribution](docs/QUOTA_ACCOUNTING_EN.md), [metering and recovery](docs/METERING.md) and [validation evidence](docs/validation/r327/RESULTS.md). Use a verified database backup and stop writers before the PostgreSQL r326 upgrade. With PACKSPHERE_DATABASE_URL set, run `python scripts/migrate_postgres.py` to preview and add `--apply` to apply migrations 0011–0013 together. Check the plan again before restarting. The default storage sampler remains approximate. Integrated byte-hours require opt-in.

**Compatibility.** Plain FTP is limited to anonymous access. Use FTPS or HTTPS for credentials. Grant HeadBucket for S3 readiness. Kubernetes admission uses /readyz and process liveness uses /healthz.

**Validation boundary.** Single-host PostgreSQL promotion and a full application read after PostgreSQL, S3 and POSIX restore were exercised locally. Independent failure domains, physical fencing and target-platform installation still require verification. Earlier sections below are historical.

---

## 0.1.0-r302 (2026-10-22)

CI read-only write protection; Compose mirror service fix; container toolchain and DEB/RPM payload adjustments; wheel metadata; OCI runtime upload caps; unlimited tenant quota persistence. Focused tests passed. Image installation, full suite, Ruff and real HA/DR tests still pending.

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

## r225 — Currency-safe receipt reconciliation

Manual non-fiscal receipt reconciliation now provides deterministic totals per currency; ambiguous cross-currency totals are null rather than silently added. The batch preview no longer requests a write row-lock; commit independently revalidates under a lock.  This does not verify bank payments or create fiscal invoices.

### r224 — Secure OCI replica configuration loading
Replica job execution and periodic scheduling now share bounded (64 KiB), no-follow reads of replica definitions using pinned directory/file descriptors. Reject symlinks, hardlinks, non-private permissions, oversized files, and concurrent replacement/modification. Regression tests cover adversarial configuration files. This does not certify HA or multinode failover.


### r221 — OCI replica scheduling atomicity
PostgreSQL advisory-lock scheduling now explicitly rolls back the complete admission transaction on history reads, enqueue flush, or commit failures. This avoids retaining partial pending jobs and releases the transaction-scoped lock. Regression tests cover database errors, partial batches and successful admission. Real multinode failover still requires validation.


## r213 — authenticated administrative closeout
Optional HMAC-SHA256 authentication of non-fiscal billing closeouts; offline verification supports `--hmac-key-file` and `--require-authentication`. Key files must be private (mode 0600). This proves shared-key possession, not bank settlement or fiscal issuance.

**r207:** Recovery staging validates the local lock inode again after restore operations before reporting success. This detects detachment or replacement of the cooperative lock; it is not distributed fencing.

**r206:** Recovery staging, read-only verification and S3 preflight accept `--hmac-key-file KEY` and `--require-authentication`. HMAC attestation verification is fail-closed before local or remote writes. Protect key permissions (0600) and keep writers stopped during coordinated recovery. This does not provide distributed fencing.

**r205:** Read-only staged recovery verification: `python -m packsphere.recovery_run ATTESTATION BUNDLE S3_EXPORT DESTINATION --verify-only` (optional `--verify-remote --bucket BUCKET`). Does not activate restored services or certify distributed consistency.

**r204:** Coordinated capture checks destination directory identity before completion and checks lock identity before releasing it. These local checks do not replace distributed fencing.

**r203:** Coordinated capture now rejects hardlinked or replaced capture locks and fails closed if the completion marker is replaced during verification. Distributed consistency still requires external fencing.



**r195:** Backup inventory now supports direct signing and full authenticated reconciliation. Distributed DR remains unverified.
r192: make PostgreSQL advisory-lock acquisition fail safe. A failed backend identification releases the acquired lock before returning the connection to its pool; if cleanup fails the connection is invalidated. Regression tests cover both branches. Physical storage fencing and real clustered validation remain open.

### r189 — Multinode lease clock consistency

In PostgreSQL deployments the database is the shared time authority for global queue lease admission, renewal, completion and expiry recovery (`clock_timestamp()`). SQLite remains a local development fallback. This mitigates worker clock skew but does **not** substitute for storage-level fencing or real clustered failover tests.

## HA lease recovery (r188)
Expired jobs requeued for retry clear previous attempt timestamps. Terminal exhaustion records a completion timestamp. Real multinode failover and storage fencing require integration testing.


## r184: Three operational workflows
1. Fleet-wide mirror audit is fail-closed and JSON-safe on invalid paths/limits (exit 3), without a partial report.
2. The database backup inventory supports `--hash-files` to produce SHA-256 entries with inode/mutation checks. This is a static catalog of locally readable files, not a transactional snapshot.
3. `backup_integrity ARCHIVE --catalog CATALOG.json` binds a backup to the catalog's recorded filename, size and hash, rejecting missing/duplicate entries and unsafe catalog files. Catalogs need external integrity protection; they are not signed.
Neither distributed fencing nor coordinated online DR nor multinode HA is certified.

## r181 — bounded OCI remote pull and atomic publication
The remote OCI pull now streams large blobs to private staging files while hashing; downloaded bytes are bounded, failed transfers are removed, and Linux renameat2 no-replace prevents publication over a concurrent destination. Remote registry integration testing remains outstanding.

### r180 OCI import integrity
Offline OCI imports now pin and verify the exact blob bytes transmitted, reject overlarge (128 MiB+) blobs and unsafe token files, and refuse unsuccessful registry responses. Use `python -m packsphere.oci_mirror_import --help`. This is not physical distributed fencing.

Repository signing trust preflight: `python -m packsphere.trust_check --format all` (see `docs/TRUST_CHECK_R179_EN.md`).

Offline repository signer rotation planning: `python -m packsphere.signer_rotation prepare --current FINGERPRINT --replacement FINGERPRINT --output plan.json`; run `verify plan.json` and `stage plan.json --name overlap|retired` before deploying changes. No private keys are stored; live signer distribution remains an operator responsibility.


## r173 — Administrative audit operations CLI
The audit lifecycle now has a standalone command (`python -m packsphere.audit_cli`) supporting `stats`, `list`, `export`, and `prune`. Filters include tenant, outcome, and timezone-aware date intervals. CSV export uses exclusive owner-only file creation; audit retention is preview-only unless `--confirm` is supplied. This closes the application-level audit inspection/export/retention workflow, not transactional audit coverage of all application mutations or infrastructure-level guarantees.


## 0.1.0-r172 — Mirror job diagnostics lifecycle (application-level complete)

- `python -m packsphere.mirror_job_reports --root STORAGE list|show|prune` exposes bounded diagnostic inspection and operator-confirmed retention cleanup.
- Read-only operations do not create storage directories. Report reads reject symlinks, nonregular and oversized objects, and detect inode replacement or mutation.
- `prune` previews by default, and `--confirm` explicitly enables removal of eligible stale reports; no active job is stopped or altered.
- This closes the local mirror **diagnostic-report operations** workflow, not distributed locking, artifact publication, or production HA certification.

## PackSphere 0.1.0-r170

r170: offline bundle restore now stages all files before atomic no-overwrite Linux publication; failed extraction does not expose a partial target. Requires renameat2 and final filesystem durability checks.


### r168 — Atomic draft and review audit
Billing draft creation and review transitions persist audit records in the same SQL transaction; audit failure rolls back the business mutation, while idempotent replay does not create new audit records. This does not cover all administrative operations or fiscal billing.


## 0.1.0-r162 — POSIX artifact reconciliation (functional scope complete)

Read-only POSIX artifact reconciliation checks tenant isolation, missing and orphan objects, content digests and sizes, unexpected entries, bounded scans and CLI failure status. Uses pinned tenant-directory and object file descriptors, refuses symbolic links/special objects, and detects replacement or mutation while inspecting. Never deletes or repairs artifacts. This closes the local POSIX **reconciliation/diagnostics** workflow at the software level; it does not certify distributed fencing, repair, production storage or database transactions.


## 0.1.0-r160 — Administrative billing closeout

Introduced `packsphere.billing_closeout.closeout` and `verify_closeout`: bounded, tenant-isolated paginated portfolio snapshot using a fixed high-water mark, canonical SHA-256 and verification; non-fiscal and no payment-provider assertions. Requires database snapshot isolation for a strictly atomic cross-page point-in-time view.

r158: Mirror/OCI workers verify PostgreSQL advisory-lock session continuity; lost heartbeat blocks successful completion. This is cooperative software fencing, not physical fencing on CephFS/NFS.

r142: Every RPM package is individually checked for signature authenticity.

Billing settlement r130: see `docs/BILLING_SETTLEMENT_R130_EN.md`; the report is non-fiscal and never confirms bank settlement.

PackSphere 0.1.0-r129: operator-recorded external receipt evidence with tenant idempotency and integrity verification; CI timeout 50 minutes. Non-fiscal, no payment processing.

## 0.1.0-r127 — Administrative billing audit and deterministic exports
See docs/BILLING_AUDIT_R127_EN.md and docs/BILLING_AUDIT_R127_IT.md. Non-fiscal only; payments remain unsupported.

## 0.1.0-r125 — Tenant billing reconciliation and increased CI timeout

Immutable non-fiscal billing drafts now support read-only tenant-scoped reconciliation, canonical SHA-256 page digests, bounded cursor pagination, and fail-closed detection of tampered stored records. CI quality job timeout increased to 45 minutes. This is not invoicing or payment processing.

## 0.1.0-r123 — Persisted non-fiscal administrative billing drafts
Tenant-scoped, idempotent immutable billing draft snapshots, API listing, integrity verification and tests. No fiscal invoice or payments are created.

#### r101: S3 export safety

S3 downloads are now bounded during transfer by their listed object size; exports in progress or failed are marked incomplete and cannot be verified or restored. Successful exports synchronize directory metadata before completion. Source listing and database quiescence are still operator requirements.


#### r100 S3 recovery verification
S3 export supports `--verify-source-after` to read back and compare the entire source inventory after export, detecting mutations during capture; cyclic listing pagination is rejected. Source writes must still be stopped: this check is not an atomic DB+S3 snapshot.

### r97 — guided staged recovery

New `packsphere-recovery-run` verifies the recovery set, preflights S3 and stages local + optional S3 restore. It does not automatically import PostgreSQL or activate secrets; remaining infrastructure tests required.

PackSphere 0.1.0-r85: verified remote OCI pull/import pipeline and queued administrative execution (operator-configured).

PackSphere 0.1.0-r77 — Five mirror hardening closures: HTTP streaming progress, FTP/S3 progress, bounded admin diagnostic downloads, retention cleanup and crash-durable snapshot pointers. Live multi-pod/S3/FTP validation remains open.

## 0.1.0-r71 — Post-restore authenticated read-only smoke checks
Added isolated live application validation, health and release checks, authentication, tenant and artifact listing, HTTPS and credential-file safety, regression tests, bilingual operational guides. No destructive operations.

**r69:** Offline recovery bundles can optionally store AES-256-GCM-encrypted secrets, requiring a separate protected passphrase file and explicit no-overwrite decryption. See `docs/ENCRYPTED_SECRETS_RECOVERY.md`.

**r68:** Offline bundles may include a safe, allowlisted configuration snapshot (`--configuration`), restored to `configuration.json` without auto-application. See `docs/CONFIGURATION_RECOVERY.md`. Bilingual PDF covers display the PackSphere logo and name above the manual title.

OCI blob publishing now records durable publication intents for monolithic and resumable POSIX uploads.

OCI upload maintenance now includes paginated expired-session inventory and active upload byte totals (r43).

## Audit (0.1.0-r33)

Admin-only searchable audit, page size 10 by default, 365-day retention, CSV export and scheduled purge. See [Audit Admin Guide](docs/AUDIT_EN.md).

### r31: transactional upload quota admission
Generic artifact uploads now enter the PostgreSQL reservation lifecycle before object storage writes and settle the reservation alongside artifact metadata. This does not yet cover OCI/S3-native repositories; see [r31 engineering notes](docs/RELEASE_R31_EN.md).

r28 adds PostgreSQL upload admission locking, strict expiry checks for job leases, and dynamic dashboard version display.

### Queue safety (r27)
Apply `migrations/0005_queue_fencing.sql` before upgrading workers on existing PostgreSQL deployments. Lease fencing rejects stale completions; external storage writes still require idempotent/conditional operations.

### Backup and disaster recovery
[Backup / disaster recovery](docs/BACKUP_DR_EN.md)

Release r19: versioned image tags and Linux packaging follow VERSION/REVISION; run `python scripts/check_release.py` before committing.

## 0.1.0-r3 dashboard and API additions

The initial web dashboard is available at `/`. It supports administrator login, tenants, uploads, usage and user creation. New read-only endpoints: `GET /api/me`, `GET /api/users` (admin only), `GET /api/tenants/{slug}/members`, `GET /api/tenants/{slug}/events`, and `GET /api/tenants/{slug}/repositories/{project}/{kind}/{channel}/{distribution}/generations`. This release is an **experimental foundation**, not production ready. See [implementation status](STATUS.md).

# PackSphere 0.1.0-r2

![PackSphere icon](assets/logo.png)

**PackSphere** is a cloud-native, multi-tenant artifact hosting platform. Its first revision provides a working authenticated file-storage API with per-tenant access control, quotas, SHA-256 integrity tracking and append-only upload accounting. APT, RPM repository indexing, OCI registry, Apptainer/Singularity native registry integration, GitHub OIDC and billing settlement are **planned, not yet implemented**.

**Creator:** Alessandro De Salvo <braket71@gmail.com>  
**License:** EUPL-1.2  
**Version:** 0.1.0 · **Revision:** 1 · **Build:** YYYYMMDDhhmmss  
**Repository:** https://github.com/desalvo/packsphere  
**Italiano:** [README_IT.md](README_IT.md)

## Quick start (Docker)

For a **new installation** run these commands from the repository root with Python 3 and Docker Compose. The first command generates independent credentials in a private `.env` file (0600), without displaying them. It refuses to overwrite an existing file.

```bash
python3 scripts/init_compose_env.py &&
docker compose config --quiet &&
docker compose up --build -d &&
curl --fail --retry 20 --retry-delay 1 --retry-connrefused http://localhost:8000/healthz
```

Use a private editor to retrieve the bootstrap password for `admin`. Keep `.env` out of source control and logs. The blank fields in `.env.example` are for manual configuration. Use a URL-safe database password and at least 32 random characters for the JWT key. The default bind is loopback. Use a TLS reverse proxy before exposing the service externally.

**Upgrades** must retain the existing configuration and database volume. The old example credentials are rejected. If you used them, rotate the PostgreSQL role password and update `.env` together, rotate the JWT key and change the administrator password in PackSphere. Rotating the key invalidates existing tokens. Changing bootstrap settings alone does not reset an existing account.

## Native Linux (Debian, EL9, EL10)

Install Python 3.11+ with pip and venv support, then `python3 -m venv .venv && .venv/bin/pip install .` and run `.venv/bin/packsphere`. Set `PACKSPHERE_JWT_SECRET`, `PACKSPHERE_BOOTSTRAP_PASSWORD`, `PACKSPHERE_DATABASE_URL`, `PACKSPHERE_STORAGE_ROOT` first. RPM and DEB packages are CI-built using `fpm`, but **native package installs require operational validation on each supported distribution** and Python compatibility checks.

## API usage

```bash
TOKEN=$(curl -fsS http://localhost:8000/api/login -H 'Content-Type: application/json' -d '{"username":"admin","password":"YOUR_PASSWORD"}' | python3 -c 'import json,sys;print(json.load(sys.stdin)["access_token"])')
curl -X POST http://localhost:8000/api/tenants -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"slug":"my-team"}'
curl -X POST 'http://localhost:8000/api/tenants/my-team/artifacts/demo.zip?visibility=public' -H "Authorization: Bearer $TOKEN" -F 'file=@demo.zip'
```

Docs: [Project](docs/PROJECT_EN.md) · [User](docs/USER_EN.md) · [Administrator](docs/ADMIN_EN.md) · [Developer](docs/DEVELOPER_EN.md) · [Deployment](docs/DEPLOYMENT_EN.md) · [Security](docs/SECURITY_EN.md) · [Roadmap](docs/ROADMAP_EN.md). Every guide has an Italian counterpart with `_IT` suffix.

## Release verification

```bash
python -m pip install -e '.[dev]'
ruff check .
pytest --cov=packsphere --cov-fail-under=70
```

This is an **early development release**, not a production-ready public SaaS service. Upload/download metering is not yet complete (downloads are not billed), registration is administrator-only, and the Kubernetes manifest assumes a pre-existing PostgreSQL service and an externally provisioned Secret.

## Deployment wizard (r2)

Run `python3 scripts/install_packsphere.py --mode docker` and select administrator credentials. Also supports `--mode podman`, `--mode kubernetes` and `--mode native`. See [deployment guide](docs/DEPLOYMENT_EN.md), [Italian guide](docs/DEPLOYMENT_IT.md) and [implementation status](STATUS.md). This is a development release, not a production-ready public hosting service.

### r4 snapshot and rollback APIs
Authenticated publishers can POST `/api/tenants/{slug}/repositories/{project}/{kind}/{channel}/{distribution}/rollback/{generation}` to activate an existing immutable generation. Public immutable files are served at `/snapshots/{slug}/{project}/{kind}/{channel}/{distribution}/{generation}/{path}`. Shared POSIX filesystem locking is required when scaling publishers; object-storage and distributed locking are not implemented.

### CI automation credentials (experimental, r5)

An administrator or tenant publisher can create a temporary credential using `POST /api/tenants/{slug}/credentials` with `{"label":"ci","scope":"publish","lifetime_minutes":60}`. The response includes the **only copy** of a bearer token; store it securely. Use this token with `POST /api/ci/{slug}/artifacts/{name}` (multipart field `file`) and `POST /api/ci/{slug}/publish`. A `publish` scope permits both upload and publish; an `upload` scope permits upload only. The token is bound to its tenant, stored as a SHA-256 digest, and can be revoked using `DELETE /api/tenants/{slug}/credentials/{id}`. Tokens currently require provisioning with an authenticated user; **GitHub OIDC exchange is not yet implemented**. Avoid static long-lived tokens in public runners.

### Experimental OCI endpoints (r6)
See [OCI adapter guide (English)](docs/OCI_EN.md) / [Guida OCI (Italiano)](docs/OCI_IT.md). The adapter supports monolithic blob uploads and manifests, **not standard `docker push` yet**.

### 0.1.0-r7 — OCI resumable upload prototype

The registry accepts authenticated `POST /v2/{tenant}/{project}/blobs/uploads/`, `PATCH` chunks and final `PUT ?digest=sha256:...`, plus upload status (`GET`/`HEAD`) and cancellation (`DELETE`). This uses local/shared POSIX storage and advisory locks. **Not yet Docker/Podman-certified**: standard Bearer registry challenge, descriptor enforcement, cleanup and distributed quota admission are pending. See `STATUS.md`.

### 0.1.0-r8 (experimental)
OCI manifests now require referenced blobs/child manifests to be present with matching sizes before a tag can be published. Registry conformance and private repositories are **not yet complete**; do not expose this release to untrusted users.

### OCI repository visibility (r9)
A publisher token can set `PUT /api/oci/{tenant}/{project}/visibility` with JSON `{ "visibility": "private" }` (or `public`). Private OCI reads require a tenant-scoped service token via `Authorization: Bearer ps_...`. This is an interim authentication flow, **not** the standard Docker Registry Bearer challenge/token protocol.

### OCI scoped-token preview (r10)
`GET /auth/token?service=packsphere&scope=repository:<tenant>/<project>:pull,push` accepts administrator or authorized member HTTP Basic credentials and returns a 10-minute signed Bearer token. Use this token to access private `/v2/<tenant>/<project>/...` endpoints. Tokens are limited to the named repository and authorized actions. This is an experimental authentication flow, **not yet a certified Docker Registry authentication implementation**; automatic challenge negotiation, `docker login` and GitHub OIDC are not yet validated. For production, use TLS and a deployment-specific strong JWT signing secret.

### r11 — OCI challenge and metering ledger
OCI private endpoints return Bearer challenges; idempotent tenant usage events are committed together with outbox rows. Payment processing and GitHub OIDC are not yet available. See [Ledger](docs/LEDGER_EN.md).

### Outbox worker (r12)
`packsphere-worker --once` verifies and acknowledges pending ledger outbox records.
`packsphere-worker --interval 5` continuously drains the queue. The Compose and Kubernetes examples include a worker.
PostgreSQL uses `FOR UPDATE SKIP LOCKED` for parallel worker coordination. Handler operations and acknowledgements must commit together; external effects require idempotent consumers. **This does not implement payment processing, invoicing or GitHub OIDC yet.**

### GitHub OIDC (r13)

The optional token exchange endpoint `POST /api/ci/{tenant}/github-oidc/exchange`
issues a **ten-minute** upload/publish credential after verification of GitHub's
RS256-signed OIDC JWT, issuer, audience and exact repository/ref allowlist.
It is **disabled by default**. Configure `PACKSPHERE_GITHUB_OIDC_RULES` as a JSON list, e.g.:

```json
[{"tenant":"default","repository_id":"123456","repository_owner_id":"98765","ref":"refs/heads/main","scopes":["upload"]}]
```

Replace all IDs with your verified GitHub numeric IDs. Publish scope must be
explicitly allowed; avoid permitting unprotected branches. See
`examples/github-publish.yml` for an integration example. Never trust unverified
JWT claims or allow PR-origin workflows to publish. Test the workflow against
GitHub-hosted OIDC before production. The example is a starting point, not a
certified end-to-end workflow.

### Billing simulation (r14)
`GET /api/billing/plans` lists example rates; authenticated `GET /api/tenants/{slug}/billing/estimate?plan=developer` returns a non-billable estimated total calculated from immutable ledger usage events. No charge, subscription, tax or invoice processing is implemented. Rates are illustrative and not commercial offers.

### Upgrade note r15
Existing PostgreSQL deployments must apply `migrations/0002_outbox_retry.sql` before upgrading the application. Outbox handlers must remain idempotent when calling external services.

### 0.1.0-r16
Multi-architecture APT indexes, strict package filename checks, immutable snapshot SHA-256 verification and dry-run retention are included.

## Repository signing (r17)
See [English signing guide](docs/REPOSITORY_SIGNING_EN.md) / [guida italiana](docs/REPOSITORY_SIGNING_IT.md). Signed APT/RPM generations are verified before activation; package-level RPM signing remains pending.

### 0.1.0-r18 — Snapshot integrity hardening
Rollback validation now rejects untracked or missing files, symlinks, duplicate checksums, and unsafe paths within repository generations. This is a local integrity control, not a substitute for signed repository metadata or production integration testing.

## Storage backends (r20)

Local, NFS and CephFS POSIX storage plus S3-compatible generic artifact objects (including Ceph RGW) are described in [Storage guide](docs/STORAGE_EN.md). OCI and APT/RPM index publication still require a persistent POSIX mount in S3 mode.

### Read-only WebDAV mounts (r21)

A user can create expiring, revocable mount credentials and browse their authorized tenants and selected projects using `/dav/` over HTTPS. Administrators can issue filtered multi-tenant views. All WebDAV write operations are denied. See [WebDAV Guide (EN)](docs/WEBDAV_EN.md) and [Italian guide](docs/WEBDAV_IT.md). `rclone mount` provides FUSE access on compatible systems; the server does not offer SFTP or an OCI-to-WebDAV virtual directory yet.


### 0.1.0-r23 — Global job admission and upload/quotas
Global queue framework with PostgreSQL admission locking and default concurrency 4 (existing synchronous endpoints are not yet enqueued); persistent admin-controlled upload limit 500 MiB, user default quota 5 GiB (admin unlimited), Ingress 1500 MiB configurable via wizard. Existing DBs: run migrations/0003_jobs_quotas_limits.sql.


### Global job recovery (r24)
Jobs now acquire a one-hour renewable lease. A background heartbeat renews long-running work; expired work is automatically re-queued (up to three claims). Administrators can inspect attempts/errors and retry failed jobs via `POST /api/admin/jobs/{id}/retry`. Existing PostgreSQL databases must apply `migrations/0004_queue_leases.sql` before restarting workers.

### Kubernetes wizard: granular Kustomize manifests (r25)

The wizard writes individually editable resources under `k8s/`, including `kustomization.yaml`, and prints `kubectl apply -k k8s/`. The `bootstrap-secret.yaml` **contains credentials** (0600) and must never be committed. A legacy aggregate `deployment.yaml` is also generated for inspection.

The optional variables `PACKSPHERE_INGRESS_CONTROLLER=nginx|haproxy|none`, `PACKSPHERE_INGRESS_CLASS`, `PACKSPHERE_INGRESS_LEGACY_ANNOTATIONS=yes|no`, `PACKSPHERE_INGRESS_MAX_UPLOAD_MIB` and `PACKSPHERE_NODESELECTOR_API`, `_WORKER`, `_QUEUE`, `_BACKUP` can be supplied before running the wizard. Selectors use comma-separated `key=value` entries; e.g. `PACKSPHERE_NODESELECTOR_QUEUE='node-role.kubernetes.io/worker=true,topology.kubernetes.io/zone=zone-a'`.

Modern `spec.ingressClassName` and compatible legacy annotations are emitted when selected. The HAProxy Tech controller uses `haproxy.org/ingress.class` as its legacy annotation; the selected ingress class must already exist. Unlike NGINX's `proxy-body-size`, no equivalent portable HAProxy per-Ingress upload limit has been asserted: configure it in the installed controller/frontend and independently keep the app-side upload limit. PostgreSQL is externally managed in this deployment; no database pod is generated. Validate using `kubectl kustomize k8s/` and `kubectl apply --dry-run=server -k k8s/` against your cluster before deployment.

## r26 — TLS and documentation / TLS e documentazione
Ingress TLS Secret is optional (`PACKSPHERE_INGRESS_TLS_SECRET`). Without one, the Ingress uses the controller default TLS behavior; check controller settings. The bilingual PDF manuals use the approved photographic cover.

### r29 OCI quota hardening
OCI blob finalization now serializes per tenant on shared POSIX storage and checks the aggregated published blob bytes across repository projects. Quotas set to null remain unlimited. Temporary upload parts are excluded from published usage. The current implementation requires a shared filesystem with correct POSIX `flock` semantics; it does not yet provide atomic S3-native quota reservation or enforce combined generic-file/OCI consumption.

### r30: durable storage admission (experimental)
The new tenant-scoped `/api/tenants/{slug}/reservations` API can reserve a byte budget with an idempotency key, enforce tenant and user limits, inspect current reservations, commit or cancel them, and expire stale entries. Admins can trigger `/api/admin/reservations/cleanup`. Run `migrations/0006_storage_reservations.sql` on an existing PostgreSQL database. PostgreSQL provides transaction-scoped admission locking; SQLite remains for local tests only. **Do not assume all existing uploads consume these reservations yet.** Automatic OCI/S3 integration and reliable billing reconciliation are pending.

### r32 OCI integrity safeguards
OCI POSIX-backed storage has additional symlink/path defenses and SHA-256 validation on reads and manifest publication. See [OCI security notes](docs/R32_SECURITY_EN.md). These changes do **not** constitute OCI compliance or production certification.


### 0.1.0-r34 — Audit purge improvements
Retention (default 365 days) and page size (default 10) are administrator-configurable. Administrators can preview and purge by configured retention, explicit timezone-aware UTC cutoff, or retaining the newest N records. Deletion is bounded per batch and does not modify automatic retention settings. / Retention e paginazione configurabili; purge manuale per data o mantenendo gli ultimi N record, con anteprima.

### Audit query validation (r35)
Audit administrative endpoints validate timezones, date ranges, outcome values and filter lengths; `/api/admin/audit/summary` provides filtered totals grouped by outcome. Logged resource identifiers redact sensitive-looking segments. The first Git commit should describe all cumulative features, not merely the latest revision.

### Audit safety (r36)
Audit input and stored settings are validated strictly; purge uses timezone-aware dates, and exported CSV remains limited to 10,000 entries. Network metadata stores only valid IP addresses.

## Complete bilingual PDF manual set (r37)

The 12 generated PDF guides in `docs/PackSphere-*-EN.pdf` and `docs/PackSphere-*-IT.pdf` now cover user, administrator, installation, developer/API, security and architecture operations, with cover release metadata and per-manual contents and diagrams. Rebuild whenever code or release metadata changes: `python scripts/build_manuals.py`; validate with `python scripts/build_manuals.py --check`. See `docs/MANUAL_BUILD_EN.md`.


### Revision 0.1.0-r38 / Revisione 0.1.0-r38
OCI streaming checksum, bounded manifest upload, 24-hour session expiry and resumable upload range validation. Full S3-native registry and production certification remain outstanding.

### OCI tag pagination (r40)
The registry's `/v2/{tenant}/{project}/tags/list` endpoint supports `n` (1–1000) and `last` (exclusive alphabetical cursor). When additional results exist, the response provides an OCI-style `Link: <...>; rel="next"` header. Mutable tag lookups are not advertised as immutable caching resources. The OCI subset is not certified for every Docker/Podman client.

## r41 OCI hardening
Repository paths, quota locks, tag directories, Content-Length and stored manifests receive additional security validation; full S3-native behavior and unified quota accounting are not yet certified.


### OCI expired upload maintenance (r42)
Authenticated publish credentials can inspect `GET /api/oci/{tenant}/{repo}/uploads/maintenance` and preview or execute `POST` with `dry_run=true|false&limit=1..1000`. Cleanup rechecks expiry under nonblocking file locks to avoid active uploads. Filesystem OCI only.

### Automated OCI upload cleanup (r44)

The POSIX OCI backend can periodically clear upload sessions older than 24 hours with `packsphere-oci-maintenance --once` (`--dry-run` previews). The dedicated Compose service and optional Kubernetes CronJob share the artifact PVC with the registry. See `docs/OCI_MAINTENANCE_WORKER_EN.md`; do not use this worker for S3-native object storage.

### Scoped OCI cleanup (r45)

Use `packsphere-oci-maintenance --once --dry-run --tenant-id 2 --repository demo` to preview cleanup for a single repository. Set `--max-reclaim-mib 512` to cap eligible bytes processed per pass; large uploads that do not fit the remaining budget are skipped and reported. Real removal requires omitting `--dry-run`. Only POSIX registry storage is supported, and the worker must have exclusive file-lock access to the shared volume.

### OCI repository integrity inventory (r46)
Publish-authorized repository credentials may access `GET /api/oci/{tenant}/{repository}/integrity?limit=100&after=<sha256hex>`.
The response reports individual blob digest, size and checksum status, a continuation cursor, and page totals. The scan is read-only and bounded to at most 1,000 blobs per request. It is a diagnostic scan, **not** an atomic quota ledger or complete cross-repository reconciliation.

### OCI tag integrity (r47)
Publisher credentials can inspect tag pointers and manifest digests without modifying data:
`GET /api/oci/{tenant}/{repository}/integrity/tags?limit=100&after=<tag>`.
The result includes `tags`, `next`, `count` and `broken`. This is read-only diagnostics, not automatic reconciliation.

### OCI repository overview (r48)
Authenticated publishers can call `GET /api/oci/{tenant}/{repository}/integrity/summary` for POSIX inventory counts and byte totals for blobs, manifests, tags and temporary upload sessions. This metadata-only inventory is not a checksum or database-ledger reconciliation; for content checks use the paginated `/integrity` and `/integrity/tags` APIs. Access is restricted to publish-capable credentials.

### OCI maintenance r49
Scheduled OCI POSIX stale-session cleanup has a standalone Compose service and a Kubernetes CronJob; the worker exits nonzero on cleanup errors so CronJob failures remain visible. Use `packsphere-oci-maintenance --once --dry-run` to preview and `--once` to purge. Requires a shared POSIX storage volume with working flock; S3 not supported.

### Shared OCI and artifact tenant quota (r50)

Generic artifact uploads and POSIX OCI blob finalization now share PostgreSQL tenant quota admission: published bytes in both formats count toward the same tenant quota. OCI monolithic and resumable finalization create persistent admission records. The existing OCI POSIX lock is retained. S3-native and fully crash-safe external publication are not yet supported; per-publisher OCI user quotas are not yet attributed.


### r51 — OCI POSIX recovery

POSIX OCI uploads now restore the last acknowledged offset after interrupted streams and synchronize blob directory entries after final publication; this is not a distributed database/filesystem transaction.

### OCI monolithic staging recovery (r52)
The OCI maintenance worker can additionally remove stale `.upload-*` files left by interrupted monolithic uploads under each repository's `blobs/sha256/` directory. Run `packsphere-oci-maintenance --once --dry-run --staging` for a preview and `packsphere-oci-maintenance --once --staging` to reclaim expired staging files. Age, tenant, repository, iteration and byte-budget filters also apply. The writer and maintenance worker coordinate via POSIX advisory `flock`; this mechanism requires reliable shared POSIX locking and does **not** cover S3-native object storage or database/filesystem transactional reconciliation.

### Expired reservation recovery (r53)
Run `packsphere-reservations --once --dry-run` to preview stale PostgreSQL storage admission holds. Run `packsphere-reservations --once` to expire them, or `--tenant-id 2 --limit 100` for a bounded tenant-scoped pass. The `reservation-maintenance` Docker Compose service runs daily; Kubernetes deployments may apply `deploy/reservation-cronjob.yaml`. This maintenance only releases expired *uncommitted reservations*: it does not delete uploaded files or reconcile committed OCI objects. Requires migration `0006_storage_reservations.sql` for existing databases.

### Artifact consistency reconciliation (POSIX)

Run `packsphere-reconcile --tenant-id 1` (or omit `--tenant-id` to scan all tenants). The command generates JSON describing missing/corrupt content, orphaned SHA-256 objects, unsafe symbolic links and mismatched sizes. Exit code 2 indicates anomalies, 0 indicates no anomalies; use `--limit 10000` and `--no-hash` to bound work. It is strictly read-only: investigate flagged objects manually before modifying storage. **It is not a transactional PostgreSQL/filesystem repair service** and does not support S3 backends.

### Publication intent journal (r55)
Publication workflows may use `packsphere.publication_journal.begin()` **and commit the intent before external storage writes**, followed by `change_state(..., 'stored')` and `change_state(..., 'committed')` after confirmed durability/metadata commit. States are `prepared`, `stored`, `committed`, and `failed`; tenant-scoped idempotency keys cannot be reused for different payloads. Apply `migrations/0008_publication_intents.sql` on existing PostgreSQL databases. Inspect incomplete intents with `packsphere-publication-recovery --tenant-id 1 --age-seconds 3600`. This report is read-only and never deletes artifacts. **Current state (r56):** authenticated tenant and CI generic-file upload endpoints now durably record POSIX publication intents before storing content and mark them committed after metadata persistence. OCI publication and S3-native providers are not yet journal-integrated. Cross-system transactional crash repair remains unavailable.

### Publication journal integration (r56)
Both authenticated generic artifact upload endpoints journal their intent before writing final POSIX objects. They recheck tenant storage quota and artifact names after the intermediate commit, then commit the artifact metadata, usage and journal completion together. If a process fails after journalling but before final metadata commit, the prepared entry remains visible to the conservative `packsphere-publication-recovery` inspector. S3 and OCI are outside this integration; no automatic deletion or repair is attempted.

### Verified POSIX publication recovery (r58)

`packsphere-publication-recovery --dry-run` previews generic-artifact journal entries that can be safely marked committed. `packsphere-publication-recovery --apply-verified` commits **only** old, nonterminal generic-artifact intentions when the corresponding database artifact metadata and safe on-disk object both exist and its SHA-256 and size match. The command never deletes or recreates content. OCI journal entries are deliberately excluded until repository identity is persistently recorded. Set `--age-seconds` to avoid recovering active operations. Test on a stopped/quiet writer installation before using `--apply-verified` in production.

### Verified OCI POSIX publication recovery (r59)

Apply `migrations/0009_oci_publication_repository.sql` on an existing PostgreSQL database. New OCI blob publications persist their repository in the journal. Use `packsphere-publication-recovery --oci --dry-run --age-seconds 3600` for inspection and `packsphere-publication-recovery --oci --apply-verified --age-seconds 3600` to mark only verifiably present OCI blobs committed. Stop or quiet concurrent writers for administrative recovery. The command does not create/delete files; legacy intents without repository identity remain uncommitted and require manual review. S3/distributed fencing remains out of scope.

### r60 recovery
Publication recovery now applies the minimum age before page limits and returns exit code 2 if any pending publication cannot be safely verified. It never deletes objects.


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


### r70 staged disaster-recovery preflight

After restoring an offline bundle, run `packsphere-offline-bundle inspect-restored /path/to/restored` to inspect the database, artifact files, and allowlisted settings without activating the installation or decrypting secrets. To copy the allowlisted settings to a new 0600 file for operator review, use `packsphere-offline-bundle stage-configuration /path/to/restored /secure/new-settings.json`. This never alters a running instance. Inspecting a staged PostgreSQL dump verifies its header, not a complete live restore. Complete the activation smoke tests separately.

### Remote repository mirroring (r73)
The new `packsphere-mirror` service can replicate HTTP(S), WebDAV(S), FTP(S), S3, rsync and SCP sources into atomic POSIX snapshots. See [docs/MIRROR_EN.md](docs/MIRROR_EN.md) for configuration, limitations and deployment. Native registry publishing and administration UI are not yet included.


**r75:** Mirror runs execute asynchronously in Global Queue; administrators can view job status and retry failed runs. Start `packsphere-queue`.

**r76:** Mirror jobs publish bounded per-job file/byte progress and terminal results; administrators can inspect `GET /api/admin/mirrors/jobs/{id}/report`. Reports do not retain source URLs, credentials or file names. Execution across several pods still requires shared storage with working advisory locks.


PackSphere r78: mirror snapshots now include SHA-256 inventories; `packsphere-mirror --config ... --root ... --verify-current` checks CURRENT, source redirects are restricted, S3 destination duplicates are refused, and inventory retention follows snapshots.

## r79 — Tenant mirror access and publication lease guard
Authenticated read-only tenant mirror listing, inventory and downloads; pre-publication lease renewal required by queue worker. Multi-node fencing and deployment verification remain pending.


### APT and DNF/YUM mirror access (0.1.0-r80)
Mirrored APT Release/InRelease/Packages and RPM repodata can be served unchanged from a verified read-only tenant snapshot at `/repositories/mirrors/{tenant}/{mirror}/{path}`. GET and HEAD accept a tenant-scoped `ps_` service token using bearer authentication or HTTP Basic with username `token`; configure credentials in apt auth.conf or DNF configuration instead of embedding them in the URL. No metadata signing, repository metadata regeneration, or OCI mirroring is performed. HTTPS is required for production.


### Mirror safety improvements (0.1.0-r82)

Mirror source inventory processing validates HTTP manifests before downloading payloads, checks redirected manifest and WebDAV listing URLs against the configured origin and path, limits inventory entries to 100,000, and refuses path collisions for supported enumerated sources. These controls do not yet provide distributed fencing, incremental OCI mirroring or a production certification.

**r82 mirroring:** HTTP/HTTPS sources publishing SHA-256 values in `mirror-index.json` can now reuse unchanged bytes from a previously verified snapshot. This reduces network requests; the configured size limit still applies to the complete logical snapshot. A second job-lease validity check runs immediately before switching `CURRENT`.

## Verified OCI layout import and PostgreSQL mirror lock (r83)

An operator can validate and import a local OCI image layout via the authenticated PackSphere registry API (`packsphere-oci-layout-import`), preserving tenant/project authorization and registry quotas. Distributed mirror workers use PostgreSQL session advisory locks to exclude competing executions of the same mirror name. See `docs/OCI_MIRROR_IMPORT_EN.md` for usage and explicit limitations: automated OCI registry pull mirroring and storage-level fencing remain open.

### Scheduled OCI replication (r86)

OCI replica definitions in `<storage_root>/oci-replicas/<name>.json` accept an optional `interval_seconds` (300–2592000). Active Global Queue workers admit due replications about once per minute; PostgreSQL serializes scheduling across workers. Omit the interval for manual-only replicas. See `docs/OCI_REPLICATION_EN.md`. Distributed filesystem commit fencing and live multi-node qualification remain outstanding.

### Publication barrier (r87)

The queue worker requires a live PostgreSQL job lease while publishing the mirror CURRENT pointer, under a row lock. SQLite is refused in distributed worker mode. This is a cooperative transaction barrier, **not** full storage-layer fencing after node partition.

### Failed mirror publication recovery (r88)

The mirror worker removes unpublished snapshot/inventory files when its lease expires or the publication barrier refuses the update. The previous CURRENT stays available. A failure after the pointer swap requires manual reconciliation; no physical fencing is implied.


## r90 – Full mirror integrity audit

Added `packsphere-mirror-audit` for non-destructive fleet-wide verification, safe JSON reports and CI exit codes. Physical fencing, S3 disaster recovery, signature completion, billing and live multi-node tests remain open.

## r91: Offline S3 tenant blob export

New `packsphere-s3-recovery export|verify` verifies S3/Ceph RGW tenant blob storage in a new directory. Requires stopped writers; S3 restore to absent target keys with read-back verification is available; OCI object namespaces and complete disaster recovery remain open.

S3 recovery: use `packsphere-s3-recovery verify-target BUCKET EXPORT --strict` to detect unexpected destination tenant blobs as well as missing or corrupted objects. Operate with all writers quiesced.

### Offline combined recovery set (r95)
With **all** writers stopped *before* both backups are captured, create the standard DB/POSIX bundle and S3 tenant-blob export, then bind the two immutable outputs:

```sh
packsphere-recovery-set create recovery.tar /secure/s3-export /secure/recovery-set.json --writers-stopped
packsphere-recovery-set verify /secure/recovery-set.json recovery.tar /secure/s3-export
```
The attestation refuses pre-existing targets and verifies both backup components byte-for-byte, including all S3 export artifacts. The acknowledgement is operator-supplied: the command cannot enforce a cluster-wide freeze. OCI namespaces outside the tenant blob export, live PostgreSQL replication, distributed fencing and real Ceph RGW testing remain outstanding.

### 0.1.0-r98 — coordinated offline PostgreSQL import (operator-controlled)
The recovery-run CLI supports --postgres-source and --postgres-destination together, importing the verified PostgreSQL dump into an existing empty separate database after local verification and S3 preflight, before optional S3 transfer. Import does not activate secrets/configuration. A remote S3 failure can occur after database import; inspect the retained staging and rerun S3 recovery explicitly. Writes must remain quiesced. This does not provide atomic recovery or physical fencing.

### r99 — verified recovery resume
An interrupted S3 restore can now resume using its existing local staged directory only when a persisted, checksummed checkpoint matches the verified recovery set. No automatic PostgreSQL reimport or credentials activation occurs. This does not provide online atomic backup or physical distributed fencing.

### S3 recovery verification safeguards (r102)
S3 recovery remote verification is byte-bounded: source and target verification reject responses larger or shorter than the signed inventory, preventing excess local temporary disk use.

### Streaming S3 verification (r103)
S3 source, target and resume verification now hashes received chunks directly with a strict byte ceiling, without creating a temporary copy of the remote object. Offline consistency and live-infrastructure certification requirements are unchanged.

## r105 publication safeguards

PostgreSQL mirror publication barriers now recheck database connectivity and queue lease ownership after the filesystem pointer swap. If connectivity or the lease is lost, the worker reports failure and the published snapshot is preserved for reconciliation. This improves failure detection; it does **not** guarantee physical fencing of an isolated writer on CephFS/NFS. Distributed validation remains mandatory.


## 0.1.0-r114 — Recovery readiness
Read-only, fail-closed offline recovery readiness gate; checks attested staged data and requires explicit operator evidence. No automatic activation. See docs/RECOVERY_READINESS_R114_EN.md.

## Recovery rehearsal r115

See `docs/RECOVERY_DRILL_R115_EN.md` and `docs/RECOVERY_DRILL_R115_IT.md` for the read-only offline recovery drill.


PackSphere 0.1.0-r119: local fail-fast recovery staging exclusion using inode-stable, mode 0600 flock locks; see docs/RECOVERY_EXCLUSION_R119_EN.md and docs/RECOVERY_EXCLUSION_R119_IT.md. This does not provide multi-node fencing or online backup consistency.


## 0.1.0-r120 — Coordinated capture attestation hardening
The coordinator now requires a positive attestation verification, durable attestation-directory synchronization, final freeze validation and fail-closed cleanup. This is not online backup or physical distributed fencing. See docs/COORDINATED_CAPTURE_R120_EN.md.


### 0.1.0-r126: tenant billing draft review
See docs/BILLING_REVIEW_R126_EN.md and docs/BILLING_REVIEW_R126_IT.md for immutable non-fiscal review workflow, digest-checked event history and optimistic concurrency.

## r132 atomic external receipt batch
See docs/BILLING_BATCH_R132_EN.md. Entries are operator declarations, not bank-verified transfers.


## 0.1.0-r136
Trusted APT/RPM metadata signer allowlist and rotation/revocation verification (policy opt-in); see docs/SIGNING_POLICY_R136_EN.md and docs/SIGNING_POLICY_R136_IT.md. Not production-certified.


## 0.1.0-r137 — enforced repository signer policy

Administrator-configured active/retired signers are enforced during repository publication and rollback. Production deployment must explicitly opt into signed-only mode; individual RPM signature validation and real-client certification remain open.

Release 0.1.0-r138: enforced RPM package signature validation whenever repository signer policy is configured. / Verifica obbligatoria delle firme dei pacchetti RPM con policy firmatari configurata.


## 0.1.0-r141 — Isolated RPM trust / Trust RPM isolato

RPM package signature checks now use a temporary RPM trust database containing only fully fingerprint-validated administrator-supplied public keys (`PACKSPHERE_RPM_TRUSTED_KEY_DIR`) when an active policy is configured. Local tests pass; end-to-end DNF, centralized key lifecycle and global transactional audit remain open. See `docs/RPM_ISOLATED_TRUST_R141_EN.md` and `docs/RPM_ISOLATED_TRUST_R141_IT.md`.


## 0.1.0-r143
RPM trust-directory permissions, package-directory symlink rejection and package mutation detection; see docs/RPM_HARDENING_R143_EN.md. Not yet production-certified.

### r144 RPM trust hardening
With an RPM signing policy, GPG fingerprint inspection and RPM key import now read identical privately snapshotted public-key bytes. See `docs/RPM_FROZEN_TRUST_R144_EN.md`. Other security work and real interoperability certification remain open.

### r145 — isolated APT signature trust / verifica APT isolata
When a repository signer policy is configured, APT signature verification uses only pinned operator-provided public keys from `PACKSPHERE_APT_TRUSTED_KEY_DIR` in a temporary GnuPG home; missing, unsafe, duplicate, revoked or unexpected keys cause rejection. / Con policy di firma configurata, la verifica APT utilizza esclusivamente le chiavi pubbliche autorizzate in un ambiente GnuPG temporaneo; chiavi mancanti, insicure, duplicate o revocate causano il rifiuto. This does not complete transactional audit or production certification.

PackSphere r148: strict production evidence mode (`--strict --report-dir`) and case-insensitive duplicate signing-policy validation; this does not certify infrastructure.

- r149: attested S3 configuration may be applied explicitly during recovery staging after verified object restore; remote post-check and operator activation remain necessary.


PackSphere 0.1.0-r150: S3 configuration remote postcheck and conservative idempotent resume; no automated activation.

### r151: conservative exact S3 absence recovery
The coordinated restore supports `--delete-absent-bucket-configuration`, only together with `--apply-bucket-configuration`. It deletes **only supported reversible** remote settings when the attested source states they are absent. Versioning remains non-reversible; a conflicting target fails closed. Deletion is explicit, non-atomic, followed by the existing remote postcheck; partial failures require operator reconciliation. This does not restore ACL, IAM, or provide online-consistent backup.

### r152 authenticated production evidence
See [authenticated production evidence](docs/AUTHENTICATED_PRODUCTION_EVIDENCE_R152_EN.md) for the optional HMAC evidence verification mechanism and its operational limitations.

## Local source consistency witness

Coordinated offline captures can optionally use `verify_local_sources=True` to hash local database and artifact files before and after collection. This detects modifications or additions during capture, refuses unsafe files, and invalidates the attestation on mismatch. It does not replace a trusted distributed freeze or provide zero-downtime online backup.

### r155 local source witness hardening

The optional `verify_local_sources=True` coordinated offline-capture witness now walks source trees using directory file descriptors, rejects symlinks and special files, and detects directory changes while scanning. It requires a trusted external writer freeze; it does not provide live backup consistency.

### Online PostgreSQL backup (r156)

`python -m packsphere.postgres_online_backup /secure/database.dump` produces a private PostgreSQL custom archive using the database MVCC snapshot, without stopping database writes. Requires `pg_dump` and libpq credentials via `PGPASSFILE` or another secure non-argument mechanism. **Not** a consistent snapshot of S3/POSIX assets; use the externally fenced coordinated capture for full disaster recovery. The command does not restore or activate services.

### PostgreSQL archive restore (r157)

Backup archives can be restored to an explicitly specified database via `packsphere.postgres_online_backup.restore(archive, target_database_url=...)`. Supply credentials through libpq environment; never put passwords in the URL. The restore inspects the custom archive, runs pg_restore with `--single-transaction`, without `--create` or `--clean`, and does not activate the installation. Restore only into an isolated, empty database under DBA control and verify it before activation. This is not a coordinated S3/POSIX recovery.


### r159 OCI publication safety
OCI remote replication checks the live PostgreSQL lock and queue lease before and after remote publication. Mid-import failures require manual reconciliation; this is cooperative fencing, not physical fencing.

### PostgreSQL standalone recovery operations (r161)
The PostgreSQL database backup/inspect/restore workflow is accessible through one CLI. Run `python -m packsphere.postgres_online_backup backup /secure/database.dump` to create a new online MVCC snapshot; `python -m packsphere.postgres_online_backup inspect /secure/database.dump` to verify its actual custom archive table of contents; `python -m packsphere.postgres_online_backup restore /secure/database.dump --target-database-url postgresql://db/isolated` to restore into a DBA-provisioned isolated empty database. The original single-path backup syntax remains supported. No automatic service activation, existing database cleanup or S3/POSIX consistency guarantee. Real PostgreSQL operational acceptance testing remains required.

### 0.1.0-r163 — Administrative closeout CLI / Esportazione chiusura amministrativa

`python -m packsphere.billing_closeout_cli export 1 /secure/closeout.json` produces a tenant-isolated administrative snapshot (PostgreSQL REPEATABLE READ). `python -m packsphere.billing_closeout_cli verify /secure/closeout.json` validates integrity offline. Non-fiscal; no bank payment verification / Non fiscale; nessuna verifica bancaria.

**r164:** Offline mirror reconciliation now safely reads bounded metadata without following symbolic links. Writer quiescence remains mandatory.


### r165 / Operational safety
OCI maintenance previews do not create lock files; post-restore smoke tests never follow redirects with credentials. Both require deployment testing for production.

### PostgreSQL restore target safety (r166)

`python -m packsphere.postgres_online_backup restore /backup/database.dump --target-database-url postgresql://db/isolated` checks that the target database has no user relations before restoring. An explicit `--allow-existing` bypasses this check; operators must isolate the target from concurrent writers. This does not provide integrated S3/POSIX consistency.


### r167 — Transactional receipt audit
Billing receipt creation and batch insertion now write an audit record in the same database transaction. Failure to persist the audit record aborts receipt writes (fail-closed); idempotent replays do not duplicate audit events. Audit event() supports commit=False for transaction owners. External payment verification and tax invoicing remain out of scope.

### r169 — Transactional non-fiscal billing audit
Draft creation, review transitions, and single/batch administrative receipt registration commit audit events in the same database transaction. Failures roll back the mutation and the session, allowing safe retries. This does not certify bank payments or provide fiscal invoicing.

### r171 — Transactional outbox operations / Operatività outbox transazionale
The usage-ledger outbox now has a dedicated operator CLI (`python -m packsphere.outbox_cli`) with `stats`, `dispatch`, tenant-scoped `dead-letters` and confirmed `requeue`. Retries and dead-letter handling remain durable and idempotency relies on event keys. Use trusted administrator access; the CLI does not replace external payment providers or multinode infrastructure tests.

La coda transazionale di utilizzo dispone ora di una CLI operativa con statistiche, invio degli eventi, ispezione dei dead-letter filtrata per tenant e reinserimento esplicito tramite `--confirm`. Non rappresenta billing fiscale e non sostituisce i collaudi multinodo.

## r175 — GitHub OIDC authorization
Exact tenant/repository/ref/workflow/event/scope authorization and unsafe trigger rejection; see docs/GITHUB_OIDC_R175_EN.md. Live GitHub integration is not certified.


### Offline recovery drill evidence (r176)
Use `python -m packsphere.recovery_drill ATTESTATION BUNDLE S3_EXPORT NEW_DEST --report /secure/drill-report.json` to perform a non-activating rehearsal and export an exclusive, durable JSON record. To validate it on an isolated machine, call `packsphere.recovery_drill.verify_report(path)`; SHA-256 detects accidental or unauthorized modification but is not a digital signature and does not certify PostgreSQL, S3, failover, or physical fencing. Never use a successful offline rehearsal as production activation approval.

Offline CLI verification: `python -m packsphere.recovery_drill verify-report /secure/drill-report.json`.


### Atomic publication journal recovery (r177)
The scheduled publication recovery worker now processes generic and OCI journals in one database transaction: either all verified transitions commit or none do. A failure during the OCI verification rolls back generic transitions already staged in the same sweep. Dry-run explicitly rolls back. External filesystem publication is not part of this transaction and still requires cooperating writers and real multinode validation.


S3 reconciliation (r178): `python -m packsphere.s3_recovery reconcile SOURCE_BUCKET TARGET_BUCKET EXPORT --source-endpoint-url URL --target-endpoint-url URL`. Read-only byte-level comparison; source writers must be quiesced.


## r182 — OCI layout validation

Offline OCI image layout validation: `python -m packsphere.oci_layout_verify /path/to/layout` checks all reachable OCI manifest, config and layer digests without credentials, network calls or publication; JSON output with exit code 0 on success, 1 on invalid layouts. It does not certify a live registry or distributed fencing.


## r183 operator commands

`python -m packsphere.mirror_audit --root /srv/mirrors --max-mirrors 10000`

`python -m packsphere.backup_integrity /secure/database.dump --sha256 EXPECTED_HEX`

`python -m packsphere.backup_inventory --root /secure/backups`

All these commands are read-only; they do not fence live writers or provide global online backup consistency.

### r185 architecture hardening

PostgreSQL job lease renewal/completion now lock job rows; expired lease recovery skips locked rows. Mirror publication transaction advisory locks use a distinct namespace from the worker session advisory lock to avoid self-deadlock. Offline recovery-set `create`, `verify`, and `preflight` accept `--hmac-key-file`; `verify` and `preflight` accept `--require-authentication`. Protect the HMAC key (`chmod 600`), distribute it via a secrets manager, and treat this as integrity authentication, **not** a consistent online snapshot or real physical fencing. Cluster failover and storage fencing remain unverified.

Queue HA: `max_concurrent_jobs` must be an integer between 1 and 128; malformed settings cause a failed claim, not uncontrolled admission.

### HA queue retry safety (r190)
During job admission, previously exhausted queued records are marked failed without creating a new lease. The operation is serialized with PostgreSQL admission and uses row locks; unrelated eligible jobs can still be claimed. This does not establish external-storage fencing.


### 0.1.0-r191 — Mirror release ownership
Mirror advisory lock release now verifies PostgreSQL ownership, fails closed on a false unlock result, rolls back on error, and never unlocks an invalidated connection. This does not provide physical CephFS/NFS fencing.


### r193: advisory lock release hardening
Failed PostgreSQL unlock or commit now invalidates the session rather than returning an uncertain backend to the pool. PID-lookup cleanup treats a false unlock as unsafe. Physical storage fencing remains outstanding.

## Backup catalog authentication

The r194 backup catalog HMAC authentication binds inventory entries to a separately provisioned secret, and `backup_integrity --catalog-key-file` refuses unsigned or modified inventory data. This is an offline DR integrity improvement, not coherent PostgreSQL/POSIX/S3 snapshots or physical fencing.

**r196:** Local backup inventory scans now pin the directory and archive descriptors and reject directory swaps or in-scan modifications. These protections do not replace a coordinated disaster-recovery snapshot.

**r198:** Backup catalog consumers share strict metadata validation; single-archive inspection refuses hardlink aliases. Does not establish cross-system disaster recovery atomicity.

**r199:** Recovery checkpoint reads now enforce no-follow, single-link inode and strict schema checks before readiness assessment.

**r202:** Local disaster-recovery staging inventory pins file descriptors and detects payload link aliasing and concurrent mutation; production multinode recovery remains unverified.

### r212 — bounded portfolio snapshot
Read-only tenant-scoped administrative portfolio snapshot endpoint: `GET /api/tenants/{slug}/billing/portfolio/snapshot?through_id=&page_size=100&max_records=10000`. Aggregates verified paginated settlement totals with a bounded record count, high watermark, page digests and whole-result SHA-256. Does not verify banking settlement or fiscal invoices.

### r213 — portable administrative portfolio evidence

Use `GET /api/tenants/{slug}/billing/portfolio/snapshot?include_evidence=true` to export bounded, tenant-scoped page evidence. Offline tools can call `packsphere.billing_portfolio.verify_portfolio_evidence(snapshot)` to verify the complete page chain, individual settlement digests, totals and snapshot digest without database access. This is unkeyed SHA-256 integrity, **not an authenticated signature, payment confirmation or fiscal certificate**. The default API response remains unchanged.

#### Authenticated portfolio evidence (r214)
For a PostgreSQL-backed administrative export, use `python -m packsphere.billing_portfolio_cli export TENANT_ID evidence.json --hmac-key-file /private/key`. Verify without database access with `python -m packsphere.billing_portfolio_cli verify evidence.json --hmac-key-file /private/key --require-authentication`. Keys must be private regular files of at least 32 bytes; unsigned legacy evidence is accepted only unless authentication is required. This is not fiscal invoicing or bank payment verification.

### Recovery readiness / rehearsal r215
Both `python -m packsphere.recovery_readiness` and `python -m packsphere.recovery_drill` support `--hmac-key-file KEY` and `--require-authentication`. Readiness performs shared-lock staging verification, rejecting concurrent restoration; no remote changes or activation are performed.

### PostgreSQL fencing acquisition failure (r216)

A dropped connection during the advisory-lock acquisition/commit is treated as
an ambiguous fencing state. The DB connection is invalidated, rather than
reused, and the mirror/OCI job fails without entering its protected section.
Physical cluster fencing and multi-node failover still require infrastructure
validation.

**r217 PostgreSQL fencing:** mirror and OCI replica jobs now invalidate their DB session if the fencing lock cannot be verified, preventing reuse of a connection with uncertain lock ownership. This is not physical fencing or a validated HA failover mechanism.

**r218:** OCI replica scheduler admission scans historical replica jobs once per scheduling pass while preserving PostgreSQL-based cross-node serialization and due-interval checks.


### 0.1.0-r219 — OCI replica schedule reconciliation
Use only the latest non-dry-run job to decide whether a replica is pending; historical queued/running jobs cannot indefinitely suppress a replica after a newer terminal attempt. Tests cover both historical and current pending jobs. Multinode failover remains unverified.

### 0.1.0-r220 — Safer OCI replica scheduling

Scheduler now rejects invalid job names, fails closed for unknown last-job states and requires timezone-aware scheduling timestamps; this prevents ambiguous admission decisions.

#### Tenant receipt ledger (r226)
`GET /api/tenants/{slug}/billing/receipts/ledger?limit=100` returns a tenant-scoped, SHA-256-digested page of non-fiscal receipt evidence. Keep the initial `through_id` on subsequent calls and advance `after_id` using `next_after_id` to export a stable bounded range. Offline verification: `packsphere.billing_receipt_ledger.verify_page(document)`. This is **not** a confirmation of payment or a digital signature.


### r227 — HA queue lease boundary and heartbeat finalization
Expired leases at the exact deadline are reclaimable; queue workers settle their heartbeat before finalizing jobs, and do not report success when the heartbeat cannot stop.

### r228 — Worker graceful drain and publication confirmation
The queue worker handles SIGTERM/SIGINT by draining a currently running job and avoiding subsequent job claims. Before external mirror or OCI publication, it revalidates the PostgreSQL lease. Diagnostic reports only indicate `completed` after the queue confirms a terminal successful transition. Lost leases leave an uncertain publication outcome requiring reconciliation; no physical distributed storage fencing is implied.


**r230:** Transactional outbox worker now drains the current batch on SIGTERM/SIGINT before exit and closes its database engine. / Il worker outbox completa il batch corrente prima dello stop e chiude le connessioni al database.

### Outbox diagnostics (r232)

Use `python -m packsphere.outbox_cli stats --tenant 1` to inspect one tenant; `inspect --tenant 1 --event-id 2` checks a dead letter without modifying it. `requeue --tenant 1 --event-id 2 --confirm --validate` refuses to replay an event that no longer agrees with the usage ledger. Without `--validate`, the legacy replay behavior is retained. These commands do not confirm external delivery.

### Tenant dead-letter batch remediation (r233)

Use `python -m packsphere.outbox_cli review --tenant 1 --limit 100` to inspect without changes. Add `--confirm` to atomically requeue the selected batch only if every event matches its ledger source. No external delivery is implied; consumers must deduplicate `event_key`.


PackSphere r234: export and verify tenant-scoped audit evidence offline with `python -m packsphere.audit_cli evidence FILE --tenant ID --hmac-key-file KEY` and `verify-evidence FILE --hmac-key-file KEY --require-authentication`. This is an administrative audit evidence feature, not a certification of complete transactional coverage.

Audit evidence archive (r235): see docs/AUDIT_ARCHIVE_R235_EN.md.


### Recovery acceptance r238
See `docs/RECOVERY_LIVE_ACCEPTANCE_R238_EN.md` and `docs/RECOVERY_LIVE_ACCEPTANCE_R238_IT.md` for the read-only S3 live acceptance gate.

## r242 — OCI offline layout verification
Strict JSON parsing, pinned manifest reads without path reopens, inode and hardlink checks on metadata and blobs. Read-only local verification; existing layout compatibility retained.

#### Non-fiscal invoice preview validation (r243)
`packsphere.invoice_drafts.verify(preview)` independently validates the documented preview schema, UTC-aware dates, plan rate cards, line calculations, tax, totals and SHA-256. It is not a fiscal invoice or evidence of payment, and does not independently attest original usage quantities.

### r244 — Immutable non-fiscal draft lifecycle

The tenant-scoped draft list now supports `after_id`, `through_id` and `limit` (1–500), providing stable, bounded cursor pagination. `GET /api/tenants/{slug}/billing/drafts/{draft_id}` retrieves one stored immutable preview and returns 404 if absent or from another tenant. Both routes verify stored document integrity on read. Previews remain non-payable and non-fiscal. No changes to existing stored records or schema are required.

### r245 — PostgreSQL recovery content evidence
Read-only REPEATABLE READ logical row digests on four core tables, signed reference HMAC, offline destination comparison, strict allowlist and fail-closed mismatch handling. This does not perform or certify atomic POSIX/S3 recovery; a quiesced source and real PostgreSQL validation remain required.

### r246 — Complete PostgreSQL logical recovery evidence
The PostgreSQL DR evidence CLI supports `capture --all-tables` for all public application tables with authenticated full-inventory comparison and automatic rejection of missing/extra tables. Previous four-table v1 evidence remains supported. Source capture requires writer quiescence; neither POSIX/S3 consistency nor external failover is certified.

### PostgreSQL DR evidence v3
Capture PostgreSQL table contents, public schema columns and sequence state using `python -m packsphere.recovery_pg_evidence capture SOURCE_URL evidence.json --hmac-key-file key --include-schema`, then compare with `verify DEST_URL evidence.json --hmac-key-file key`. Requires a quiesced source/target; sequence values are not MVCC snapshots and can change concurrently. This does not certify distributed PostgreSQL/POSIX/S3 atomicity.


### r248 post-restore smoke
Read-only deployment identity and revision validation via `python -m packsphere.post_restore_smoke https://HOST --token-file /secure/token --expected-revision 248`. Credential files are read by pinned private inode, with hardlink/symlink, mutation and size checks. No production environment changes.

### r249 storage reservation expiration worker
Run `python -m packsphere.reservation_worker --once --dry-run` to preview expired holds. Periodic mode handles SIGTERM/SIGINT by completing the current database sweep before exiting; no new sweep starts after shutdown is requested. The worker only expires abandoned reservation holds, never deletes published artifacts. PostgreSQL is required for multiworker tenant serialization.

#### r250 scheduled maintenance worker lifecycle
`python -m packsphere.backup_worker --once` runs one scheduled backup cycle; without `--once` the worker runs periodically if backup is enabled. `python -m packsphere.audit_worker --once` runs one audit retention sweep; use `--interval-hours 24` for periodic operation. Both workers drain after their current cycle on SIGTERM/SIGINT, avoid starting further cycles and dispose their database engine. Scheduled backups remain **single-leader only**; deploy with CronJob `concurrencyPolicy: Forbid` or a single dedicated instance, not concurrent replicas.

## r254 — Workflow improvements
Receipt ledger verification streams pages and rejects trailing data; OCI batch verification detects replaced root/child directories. These changes do not constitute distributed HA or DR certification.

#### r257 security and DR changes
API mutation audit preflight and final response now share an audit request identifier; preflight logs redact user-controlled path details. Strict DR activation requires authenticated v3 PostgreSQL evidence covering table content, column definitions and sequence state. This remains an acceptance check, not distributed transaction atomicity.

#### r261: transactional audit integration primitive

For application operations using a single SQLAlchemy session, call `packsphere.audit.append_in_business_transaction(session, ...)` within the same active transaction as the business changes, and let the caller commit once. Rollbacks then revert both the business change and its audit record. Existing preflight HTTP audit remains separate: this primitive must be explicitly integrated into each mutation workflow before global atomic-audit coverage can be claimed.

Recovery readiness additionally rejects invalid explicit PostgreSQL database identifiers before attempting external verification. No distributed-atomic recovery or physical fencing guarantee is implied.


### r274 — POSIX backup write rollback
Failed exclusive backup writes remove only the inode created by that write; an existing or concurrently replaced backup is not deleted. Fault-injection tests cover partial copying, safe retry and no-clobber semantics. Distributed atomicity and complete DR remain open.

### r276 — atomic POSIX backup publication
POSIX database backup files are now staged and fsynced before an exclusive atomic hard-link publish, so replicas cannot observe partially copied files and concurrent writers cannot overwrite an existing backup. This does not establish cross-system distributed snapshot atomicity.

### r278 — coordinated offline capture finalization

A final directory sync failure after removing the incomplete marker now
reinstates the marker (best effort) and revokes the attestation. Distributed
writer fencing and atomic PostgreSQL/POSIX/S3 snapshots are not yet implemented.

### r279 — Recovery staging integrity
Recovery staging is verified again immediately before and after S3 restore, detecting local staged-file tampering around remote writes. This does not provide distributed snapshot atomicity or fencing.

### r280 — Recovery boundary consistency

- Coordinated offline capture with `verify_local_sources=True` now compares the pinned local source witness at every backend boundary and before final completion, rejecting local writes before the next remote operation or attestation. An externally enforced cross-node writer freeze is still required.
- Recovery with S3 bucket configuration application re-verifies the complete remote object namespace after configuration changes and rechecks the local staging checkpoint before reporting success.
- Read-only remote recovery verification rechecks the local checkpoint after remote inspection, refusing mixed-time certification. Four dedicated fault-injection tests exercise these boundaries.

### r283 — In-flight external freeze assertions for offline capture

The coordinated offline capture now threads its caller-supplied, generation-bound
external freeze assertion into the PostgreSQL/POSIX bundle creation, S3 export,
remote S3 source revalidation, and bucket configuration capture. The freeze is
rechecked at backend operations and on streamed S3 chunks, not just between
phases. An expired assertion aborts the capture and prevents recovery-set
attestation; the S3 export retains its incomplete marker. This remains a
cooperative external barrier: the application does not itself fence all remote
writers or provide cross-backend atomic snapshots.

### r284 — Descriptor-bound late capture revocation

When a coordinated capture loses its external freeze or PostgreSQL advisory
session after publication, best-effort attestation revocation now uses a
verified directory descriptor and `dir_fd`-relative filesystem operations.
This prevents a concurrent symlink/directory replacement from redirecting
cleanup into another directory. The attestation is removed only if its inode
still matches the published evidence. This is not distributed writer fencing.

### r285 — Final freeze certification under the local capture mutex

The coordinated recovery capture now validates its freeze generation and PostgreSQL
session lock **before releasing the local capture mutex**, then checks again after
mutex exit. A failed check after publication revokes the current attestation
using the directory-identity-safe rollback path. This closes the publication-to-
local-unlock certification gap for cooperating captures; it does not fence
non-cooperating external writers or provide atomic multi-backend snapshots.

### Optional coordinated recovery writer fencing (r296)

For a PostgreSQL deployment, set `PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE`
to a stable resource identifier shared by **all** PackSphere instances and the
`distributed_lock_resource` argument of coordinated recovery capture. This
activates cooperative shared PostgreSQL advisory locks around artifact storage
writes, APT/RPM repository publication, and OCI upload/manifest/visibility
mutations. OCI writes rejected by an active capture return HTTP 503. An OCI
expired-upload maintenance dry-run remains read-only and does not acquire the
lock. A configured non-PostgreSQL database is rejected at startup.

**Limitations:** The flag does not freeze uncooperative POSIX/S3 clients, direct
SQL writers, or all background and administrative mutation paths. Do not treat
this setting as an online, atomic multi-backend snapshot guarantee. Use an
operator-enforced write freeze and verify it throughout coordinated capture.

### OCI replication and recovery fencing (r297)
When `PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE` is configured on the queue worker, OCI replication also holds a PostgreSQL shared advisory lock for its entire remote transfer and publication. This conflicts with a coordinated recovery capture's exclusive lock for the same resource. The lock does **not** prevent independent writers on the destination registry from modifying it; external storage and registry access must be quiesced separately for coherent disaster recovery.

### Recovery fencing for maintenance workers (r299)

When `PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE` is configured on the
backup worker, audit-retention worker and global queue worker, these
processes acquire the PostgreSQL shared recovery writer lock while they
mutate backup files or database state. The scheduled backup worker holds
the lock across backup creation, replication, retention cleanup and audit
purge. The queue worker holds it across backup creation, and the independent
audit worker holds it across each retention sweep. A competing coordinated
recovery capture holding the matching exclusive advisory lock causes these
cooperative operations to fail rather than publish concurrently.

All workers must use the *same* resource string as the recovery capture,
and PostgreSQL is required when the variable is set. Existing installations
without the variable keep the previous behavior. These advisory locks do
not fence third-party database connections or external POSIX/S3 writers.
A consistent multi-backend recovery capture still requires an operator-
enforced global write freeze and independent verification.

### Strict disaster-recovery capture (r299)

`coordinated_capture.capture(..., require_strict_fencing=True, attestation_hmac_key_file=...)` now requires a private HMAC key (32–4096 bytes, mode 0600), PostgreSQL distributed capture lock, generation-bound external freeze, local source verification and S3 bucket configuration capture. These are admission and evidence controls, **not** a substitute for stopping non-cooperating writers. See `docs/DR_CLOSURE_GATES_R299_IT.md` for outstanding closure gates.

### PostgreSQL recovery URLs (r300)

Recovery live checks and content snapshots accept the deployment URL scheme
`postgresql+psycopg://`. Plain `postgresql://` URLs use the packaged psycopg 3
driver; explicit `postgresql+psycopg2://` requires separately installed psycopg2.
No credentials or deployment settings are changed by this compatibility fix.
Incomplete signed v1 inventories continue to fail before any database access.

### Authenticated offline recovery benchmarking (r301)

`python -m packsphere.recovery_benchmark` provides `run`, `verify` and `history`:
monotonic rehearsal timing, enforceable budget exit codes, HMAC-authenticated
reports and same-bundle history comparison. See `docs/RECOVERY_BENCHMARK_EN.md`
and `docs/RECOVERY_BENCHMARK_IT.md`. It does not activate services or certify
production RTO/RPO or distributed DR.

### r325 - Managed hourly storage observations

Optional `packsphere-storage-metering-worker` supports restart-safe bounded tenant
sampling, replay validation and dry-run. Deployment instructions and limitations:
`docs/STORAGE_METERING_SERVICE_EN.md`, `docs/STORAGE_METERING_SERVICE_IT.md`.
The observation is approximate, not an exact byte-hour integral.
