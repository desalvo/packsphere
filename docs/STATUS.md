## r301 - Authenticated offline recovery benchmarks

- New run/verify/history CLI with monotonic timing and explicit local rehearsal budgets.
- Mandatory authenticated source set and HMAC report verification; private atomic no-replace publication.
- Same-bundle history with duplicate-run rejection, median/worst/best duration and budget failures.
- Local signed-bundle staging tested end to end; production PostgreSQL/S3/HA and RTO/RPO remain unverified.
- IT/EN operational instructions, source-driven PDF manuals and development status updated.


### r257 — Audit request correlation and strict PostgreSQL evidence

- API mutation preflight and terminal HTTP audit share a request identifier, allowing operators to reconcile attempted operations with outcomes. The initial resource is recorded as a generic route family to avoid storing untrusted URL segments.
- Strict DR activation rejects PostgreSQL evidence below the complete v3 schema-and-sequences format and requires an affirmative schema comparison. Non-finite JSON evidence values are rejected.
- These safeguards do not make audit events atomic with business writes, and do not guarantee atomic PostgreSQL/POSIX/S3 recovery. HA/DR remain un-certified pending integration and fault-injection testing.

### r261 — Transaction-bound audit primitive and DR identity input validation

- `audit.append_in_business_transaction()` records the audit outcome inside the caller's *existing* SQLAlchemy transaction. The caller commits or rolls back both application rows and the audit record together; no implicit commit is performed. This is an opt-in integration primitive, **not** yet global coverage of HTTP mutation paths.
- Recovery readiness rejects malformed explicit PostgreSQL database identities and missing live destination URLs before reading the recovery set; existing strict-activation behavior remains compatible.
- Regression tests cover commit/rollback consistency and fail-fast recovery parameter validation.
- Full transactional audit coverage, cross-system atomicity across PostgreSQL/POSIX/S3, fencing and real multinode fault tests remain OPEN.

### r261 — Audit transaction integration and strict DR preflight

- Account password changes, DAV token issuance/revocation, administrative limit updates and user quota updates now insert an audit record in the same SQLAlchemy transaction as the business mutation.
- Strict DR activation rejects missing independent PostgreSQL, S3, HMAC and content-evidence inputs before reading the recovery set.
- The broader global audit and atomic PostgreSQL/POSIX/S3 restore remain unverified and open.

## r273 — transactional audit for administration and CI
- Audit settings updates now commit configuration and business audit together.
- Administrative audit purge records the operation in the same DB transaction as deletions; dry-runs remain read-only.
- CI artifact upload records audit in the metadata transaction (blob writes remain external, not atomic with SQL).
- Added HTTP coverage for audit configuration and purge; distributed HA and coordinated DR remain unfinished.

### r273
- Replica backup ingress: backup metadata and security audit are committed together, and failure rolls back SQL metadata and attempts to remove the stored replica. Idempotent duplicates do not add audit events.
- Audit settings API: explicit SQL rollback on validation and audit/commit failure.


### r274 — POSIX backup write rollback
Failed exclusive backup writes remove only the inode created by that write; an existing or concurrently replaced backup is not deleted. Fault-injection tests cover partial copying, safe retry and no-clobber semantics. Distributed atomicity and complete DR remain open.

### r275 — atomic POSIX backup publication
- POSIX backup writes are staged as private same-directory temporary files, fsynced before publishing, and made visible via exclusive atomic hard link. Readers never see an incomplete final backup.
- Competing publishers cannot replace an existing backup; failed copy and competing publication cleanup leaves no temporary files.
- Dedicated tests cover invisible partial writes, racing publishers, interrupted writes, and legacy cleanup behavior.
- Atomic publication does not imply transactional coordination with the database, S3, or cross-node distributed recovery.

### r276 — rollback condizionale della pubblicazione POSIX
La pubblicazione del backup POSIX resta basata su staging, fsync del file e hard link esclusivo. In caso di errore del fsync della directory successivo al link, il writer rimuove il nome pubblicato soltanto se punta ancora allo stesso inode della staging area; le sostituzioni concorrenti non vengono cancellate. La rimozione è una compensazione best-effort: in presenza di errori persistenti del filesystem, la durabilità e la pulizia non possono essere garantite. Aggiunti test di fault injection per fsync fallito, retry e sostituzione concorrente. La consistenza distribuita PostgreSQL/POSIX/S3 resta aperta.

### r278 — Coordinated capture finalize failure

A failed final destination-directory fsync now triggers best-effort restoration of
`.capture-incomplete` and retirement of the recovery-set attestation. A dedicated
fault-injection test verifies failure does not expose an apparently complete set.
This is not remote writer fencing or atomic cross-backend snapshotting.

### r278 — Recovery checkpoint durability
- Recovery stage checkpoint publication retracts its own inode when directory fsync fails, preserving pre-existing checkpoints and allowing an explicit retry. Durability remains best-effort on a failing filesystem.
- Added fault-injection and exclusive-publish regression tests.

### r279 — Recovery staging integrity at S3 write boundary
The recovery orchestrator revalidates the staged local checkpoint and complete file inventory immediately before S3 writes and again after remote verification. Corruption blocks remote writes or prevents a successful result, respectively. This is a local integrity gate, not distributed writer fencing or cross-backend atomicity.

### r280 — Coordinated capture and recovery verification boundaries

The optional local source witness is checked after each capture phase, after attestation creation, and before final return. The recovery stage revalidates S3 after bucket configuration application and the local checkpoint at finalization. Read-only remote verification checks the local checkpoint after remote verification. These checks do not provide distributed writer fencing or an atomic cross-backend snapshot; full HA/DR remains open.

### r281 — Capture-time external fencing generation checks

- Propagate the coordinated capture's generation-bound freeze assertion through
  the offline bundle, per-object/per-chunk S3 export and source verification,
  and per-operation bucket configuration reads.
- Reject a revoked assertion during long-running operations before issuing
  further remote reads or publishing a completed capture.
- Add five regression tests for mid-stream revocation, source revalidation,
  configuration reads, offline bundle and coordinator propagation.
- External write isolation and atomic cross-backend snapshots remain open.

## r282 — Distributed capture lock and late completion safety
- Optional PostgreSQL advisory session lock serializes cooperating coordinated captures by an explicit shared resource ID, checked through the capture phase boundaries.
- Finalized captures are revoked best-effort if either local or distributed lock validation or the freeze generation fails on context exit.
- The external write freeze remains mandatory; this does not physically fence writers or prove atomic cross-backend snapshots.

## r283 — Release manuals and identity-safe capture rollback
- Regenerated all 12 bilingual manuals for revision 283; documentation and release contract tests pass.
- On capture failure, cleanup is bound to the original destination directory inode and uses directory-relative operations with no symlink following. A replaced destination is never used to remove foreign evidence.
- Only the attestation inode published by this capture is eligible for rollback. If another actor replaces it, preserve the replacement and keep the capture marked incomplete.
- Added fault-injection tests for destination symlink swap and concurrent attestation replacement.
- This does not constitute remote writer fencing or atomic cross-backend snapshots.

## r284 — Descriptor-bound late capture revocation
- Late freeze or distributed-lock failures revoke recovery attestations using a verified original directory descriptor and directory-relative operations.
- Protect against path replacement between directory validation and marker/attestation cleanup, including symlink swaps to unrelated directories.
- Preserve attestations replaced by another actor using inode identity checks; rollback remains best-effort on persistent filesystem failures.
- Added regression tests for a directory swap during descriptor acquisition, replacement evidence and preexisting symlink targets.
- Distributed writer fencing and atomic cross-backend snapshots remain outside this change.

## r285 — Final freeze certification under the local capture mutex
- Verify external freeze generation and PostgreSQL distributed capture session while the local capture mutex remains held, before allowing another cooperating local capture to enter.
- Revalidate after local mutex exit; a late failure revokes only the current capture attestation.
- Three regression tests cover lock-held verification, lost freeze at the lock boundary, and mutex-exit failure compensation.
- Non-cooperating writers and cross-backend atomic snapshots remain out of scope.

## r286 — Capture revocation marker validation
- Reject preexisting symlink or hard-linked incomplete markers during late revocation.
- Correct incomplete-marker line termination; add regression tests.
- Distributed writer fencing remains incomplete.

## r287 — Parent-directory-bound local capture fencing
- Open the local capture lock relative to a no-follow directory descriptor, binding the mutex to the original parent inode.
- Reject parent directory replacement or symlink swaps before and after the critical section, and preserve the existing lock inode checks.
- Three new tests exercise parent rename, symlink replacement and refusal of symlink parents; regression includes historical capture lock tests.
- This prevents a local capture mutex path redirection but does not fence remote writers or make cross-backend snapshots atomic.

## r288 — Fail-closed recovery attestation revocation
- An unsafe symlink or hard-linked incomplete marker can no longer veto revocation of an attestation belonging to the failed capture.
- A racing marker creation (EEXIST) is preserved without blocking attestation revocation.
- Added fault-injection tests for marker races and hardlinks. The remote writer fencing and cross-backend atomic snapshot remain incomplete.

## r289 — Recovery revocation durability fault injection
- Repair escaped comment corruption in the revocation handler.
- Continue to revoke a failed capture attestation even if the newly created incomplete marker cannot be fsynced.
- Preserve untrusted pre-existing markers and attestations belonging to other captures.
- Add marker fsync fault-injection and symlink regression tests.
- Distributed writer fencing remains incomplete.

## r290 — Independent recovery attestation revocation
- A marker stat/open/write/fsync failure no longer aborts attestation revocation.
- Existing foreign markers remain untouched.
- Added fault injection for marker permission errors and marker stat errors.
- Distributed writer fencing and atomic multi-backend snapshot remain open.

## r291 — Descriptor-bound completion marker finalization
- Final marker verification, unlink, and fsync are now performed through the same original-directory file descriptor, rejecting directory replacement before and after publication.
- A concurrent rename/symlink swap can no longer redirect completion-marker deletion to another recovery directory.
- Added targeted adversarial finalization tests. Full distributed writer fencing and cross-backend atomicity remain open.

## r292 — Strict coordinated capture admission policy
- Added opt-in `require_strict_fencing=True` to coordinated capture, rejecting missing distributed PostgreSQL lock, empty resource identity, non-boolean freeze generation, or disabled local source inventory.
- Admission validation runs before any capture destination is created or remote snapshot activity begins.
- This is a configuration safety gate, **not** distributed writer fencing or a cross-backend atomic snapshot. A caller-enforced, verifiable write freeze remains mandatory.

## r293 — Cooperative distributed writer fencing primitive
- Added `packsphere.writer_fencing.coordinated_writer_lock(engine, resource)` for PostgreSQL session-scoped shared advisory locks using the *same key* as the capture exclusive lock.
- A participating writer is rejected when a capture holds the exclusive lock, and an exclusive capture cannot start while participating writers hold shared locks.
- Writer sessions check PostgreSQL backend identity and `pg_locks` ownership, fail closed on lost locks and invalidate uncertain connections.
- **Not end-to-end writer fencing yet:** all DB/POSIX/S3 mutation paths must be instrumented with this context, and direct external writers cannot be blocked by PostgreSQL advisory locks.

## r294 — Cooperative fencing at POSIX and S3 artifact writes
- POSIX and S3 artifact store constructors accept an optional PostgreSQL fencing engine and shared resource identity.
- Each put operation holds a shared advisory lock across filesystem publication or S3 upload, with lock assertions before and after the mutation.
- Default unfenced behavior remains for legacy installations; strict production configuration must explicitly opt in.
- Direct external writers and repository/OCI write paths remain outside this coverage; global fencing is not yet complete.

## r295 — Repository and OCI writer fencing integration
- Opt-in `PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE` activates the same PostgreSQL shared advisory lock across POSIX/S3 artifact storage, APT/RPM generation publication, and OCI uploads/manifests/visibility/expired-upload cleanup.
- Capture must use the **same resource identity** as all participating writers; blocked OCI writes respond HTTP 503 and blocked repository publications return PublishError.
- Fail-fast on non-PostgreSQL engines or invalid resource identities; configuration remains optional for compatibility.
- Tests cover lock lifetime, refusal before filesystem mutation, OCI endpoint admission, maintenance dry-run bypass, and storage factory wiring.
- Outstanding: external non-cooperating writers, OCI background workers, all database mutations, cross-backend atomic snapshots and distributed restore end-to-end.

## r296 — Cooperative fencing for background mirror writers
- Wrap the complete mirror run, including transfer, publication and pruning, in the shared PostgreSQL writer lock when configured.
- The global queue worker now propagates the recovery fencing resource and validates PostgreSQL at startup.
- Mirror publication checks revalidate fencing session before/after existing lease guard.
- Still requires all external writers and other workers to participate; not an atomic cross-backend snapshot.
- Standalone mirror CLI also propagates the same configured fencing resource.

## r297 — OCI replication cooperative writer fencing
- Remote OCI replication jobs now accept optional shared PostgreSQL writer fencing.
- Queued OCI replication passes the configured recovery fencing resource to the full replication lifecycle, including the remote import.
- Lease and distributed mirror lock checks remain active before and after remote publication.
- Partial fencing configurations are rejected before staging. Dry-run keeps read-only validation behavior.
- This is cooperative only: remote registries and external writers that do not use the shared lock are not fenced.

## r298 — Cooperative recovery fencing for maintenance workers

- Added optional shared PostgreSQL recovery writer fencing to the entire scheduled backup lifecycle: database backup, replica transfer, backup retention cleanup and audit purge.
- Added fencing to queued backup creation and independent audit-retention worker sweeps.
- Fail-fast on incomplete fencing configuration and non-PostgreSQL deployments when fencing is enabled.
- Added regression tests for lock coverage, capture conflicts and compatibility without fencing.
- External/noncooperative writers and atomic multi-backend snapshots remain open.

## r299 — Authenticated strict DR evidence
- Strict coordinated capture now refuses absent, insecure or invalid HMAC attestation keys before I/O.
- Strict mode requires captured S3 bucket configuration and verifies the authenticated recovery set.
- The existing operator freeze remains a required external safety prerequisite; rogue writers are not fenced.
- DR remains NOT fully closed until real multi-backend restore tests and enforcement against noncooperative writers pass.

### r299 verification notes
- 114 targeted tests passed (strict capture, recovery, release/manual contracts).
- Full-suite attempt reached 698 passing tests before failing `test_r245_postgres_content.py::test_roundtrip_and_drift`: older test supplies a partial v1 PostgreSQL inventory, now rejected by the stricter `recovery_pg_evidence.compare` validator. This is not resolved by r299.
- The old mock connection in `test_r158_lock_session.py` was updated to implement `invalidate`, matching the SQLAlchemy connection interface.
- **Not production DR-certified:** live PostgreSQL/POSIX/S3 restore drills and enforcement of external writer quiescence are outstanding.

## r300 — PostgreSQL recovery driver compatibility

- Live recovery and signed-content inventory accept Compose's psycopg 3 URL scheme; implicit PostgreSQL URLs use the packaged driver.
- Malformed v1 inventory types fail with ValueError before database I/O; signed truncated inventories remain rejected.
- Legacy r245 fixture now supplies the mandatory complete inventory. 51 focused PostgreSQL/strict-capture/fencing tests passed.
- Global lint remains open: 1700 findings, versus 1701 measured on the original r299 package. Changed modules pass lint.
- Full regression result is recorded in DEVELOPMENT_STATUS.md. Real distributed DR/HA gates remain open.
