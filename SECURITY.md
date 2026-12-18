r192: make PostgreSQL advisory-lock acquisition fail safe. A failed backend identification releases the acquired lock before returning the connection to its pool; if cleanup fails the connection is invalidated. Regression tests cover both branches. Physical storage fencing and real clustered validation remain open.

### r180 OCI importer
OCI layer and manifest bytes are digest-checked immediately before upload; token file permissions, type and size are checked on the opened descriptor. Maximum single payload: 128 MiB. Registry endpoint must use HTTPS; redirects are prohibited.


## r173 — Administrative audit operations CLI
The audit lifecycle now has a standalone command (`python -m packsphere.audit_cli`) supporting `stats`, `list`, `export`, and `prune`. Filters include tenant, outcome, and timezone-aware date intervals. CSV export uses exclusive owner-only file creation; audit retention is preview-only unless `--confirm` is supplied. This closes the application-level audit inspection/export/retention workflow, not transactional audit coverage of all application mutations or infrastructure-level guarantees.


## 0.1.0-r172 — Mirror job diagnostics lifecycle (application-level complete)

- `python -m packsphere.mirror_job_reports --root STORAGE list|show|prune` exposes bounded diagnostic inspection and operator-confirmed retention cleanup.
- Read-only operations do not create storage directories. Report reads reject symlinks, nonregular and oversized objects, and detect inode replacement or mutation.
- `prune` previews by default, and `--confirm` explicitly enables removal of eligible stale reports; no active job is stopped or altered.
- This closes the local mirror **diagnostic-report operations** workflow, not distributed locking, artifact publication, or production HA certification.

r142: all RPM files receive a separate signature verification.

# Security policy

Do not open a public issue containing vulnerabilities, user data or secrets. Contact the project maintainer privately at braket71@gmail.com. This is a pre-production release.


## 0.1.0-r141 — Isolated RPM trust / Trust RPM isolato

RPM package signature checks now use a temporary RPM trust database containing only fully fingerprint-validated administrator-supplied public keys (`PACKSPHERE_RPM_TRUSTED_KEY_DIR`) when an active policy is configured. Local tests pass; end-to-end DNF, centralized key lifecycle and global transactional audit remain open. See `docs/RPM_ISOLATED_TRUST_R141_EN.md` and `docs/RPM_ISOLATED_TRUST_R141_IT.md`.


## 0.1.0-r143
RPM trust-directory permissions, package-directory symlink rejection and package mutation detection; see docs/RPM_HARDENING_R143_EN.md. Not yet production-certified.

### r145 — isolated APT signature trust / verifica APT isolata
When a repository signer policy is configured, APT signature verification uses only pinned operator-provided public keys from `PACKSPHERE_APT_TRUSTED_KEY_DIR` in a temporary GnuPG home; missing, unsafe, duplicate, revoked or unexpected keys cause rejection. / Con policy di firma configurata, la verifica APT utilizza esclusivamente le chiavi pubbliche autorizzate in un ambiente GnuPG temporaneo; chiavi mancanti, insicure, duplicate o revocate causano il rifiuto. This does not complete transactional audit or production certification.

PackSphere r148: strict production evidence mode (`--strict --report-dir`) and case-insensitive duplicate signing-policy validation; this does not certify infrastructure.


### r165 / Operational safety
OCI maintenance previews do not create lock files; post-restore smoke tests never follow redirects with credentials. Both require deployment testing for production.


### r167 — Transactional receipt audit
Billing receipt creation and batch insertion now write an audit record in the same database transaction. Failure to persist the audit record aborts receipt writes (fail-closed); idempotent replays do not duplicate audit events. Audit event() supports commit=False for transaction owners. External payment verification and tax invoicing remain out of scope.

### r169 — Billing fail-closed audit
The non-fiscal billing lifecycle uses atomic audit for mutations and explicit rollback on receipt errors. Other administrative endpoints have not been certified for end-to-end transactional auditing.

## r175 — GitHub OIDC authorization
Exact tenant/repository/ref/workflow/event/scope authorization and unsafe trigger rejection; see docs/GITHUB_OIDC_R175_EN.md. Live GitHub integration is not certified.


### Offline recovery drill evidence (r176)
Use `python -m packsphere.recovery_drill ATTESTATION BUNDLE S3_EXPORT NEW_DEST --report /secure/drill-report.json` to perform a non-activating rehearsal and export an exclusive, durable JSON record. To validate it on an isolated machine, call `packsphere.recovery_drill.verify_report(path)`; SHA-256 detects accidental or unauthorized modification but is not a digital signature and does not certify PostgreSQL, S3, failover, or physical fencing. Never use a successful offline rehearsal as production activation approval.


## r183 operator commands

`python -m packsphere.mirror_audit --root /srv/mirrors --max-mirrors 10000`

`python -m packsphere.backup_integrity /secure/database.dump --sha256 EXPECTED_HEX`

`python -m packsphere.backup_inventory --root /secure/backups`

All these commands are read-only; they do not fence live writers or provide global online backup consistency.

### r185
Recovery-set HMAC authentication uses a private local key of at least 32 bytes and mode 0600; use `--require-authentication` for fail-closed recovery checks. Keep secret keys out of archives and logs. This is not a signing-key distribution or cross-system snapshot-consistency solution.

## Backup catalog authentication

The r194 backup catalog HMAC authentication binds inventory entries to a separately provisioned secret, and `backup_integrity --catalog-key-file` refuses unsigned or modified inventory data. This is an offline DR integrity improvement, not coherent PostgreSQL/POSIX/S3 snapshots or physical fencing.
