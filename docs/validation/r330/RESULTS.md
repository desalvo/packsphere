# PackSphere 0.1.0 r330 · Release candidate

All 13 jobs passed on [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372), including RC qualification. Local replay verified every archived report and matched all three package digests.

[Source](https://github.com/desalvo/packsphere/commit/5fb30030b78dd611c32bd0d01e09726d09968101) · [Qualification](qualification/qualification.json) · [Test matrix](../../PRODUCT_ACCEPTANCE.json) · [Scope](../../PRODUCT_STATUS_R330.md)

| Check | Result |
| --- | --- |
| General suite | 1768 passed with 79.39% coverage. All 24 deferred cases matched successful dedicated cases by identifier. Group totals overlap. |
| Source integrity | Three Gitleaks passes on tracked content, extracted PDF text and changes since the cleanup baseline. Clean Ruff and 12 verified manuals. |
| [Database](qualification/cases-database.json) | 44 passed including termination after file and directory fsync, around metadata commit, after the audit outcome and during outbox delivery and retry. |
| [Console and mount](qualification/cases-browser.json) | 14 passed. 13 console screens in both languages, operator diagnostics, APT rollback, scoped WebDAV and actual read-only FUSE mount. |
| [Primary loss](qualification/crash.json) and [partition](qualification/fence.json) | Four guest boots. Both scenarios preserved and completed 2/2 jobs. Duplicate completion and stale writers were refused. Manual promotion took 1.377 and 1.54 seconds respectively. Lease expiration was accelerated after a live lease check. |
| [Disaster recovery](qualification/site-recovery.json) | Two cold restores on one runner with writes paused. Recovered 2/2 and 4/4 acknowledged objects in 2.8175 and 2.9372 seconds, with two new verified writes per target. |
| [OCI Distribution](qualification/conformance.json) | All 73 applicable cases passed with 6 reviewed conditional skips. ORAS, crane, Skopeo, Docker, Podman, Apptainer and a 129 MiB HTTPS transfer were tested. |
| [Runtime](qualification/runtime.json) | Private payload and byte accounting survived Docker and Podman restarts and Kubernetes pod replacement on PostgreSQL and PVC storage. |
| Native clients | 48 steps across Ubuntu 24.04, Debian 13, Rocky Linux 9 and 10. Each started from r327, r328 and r329. APT and RPM trust stores accepted the overlap, rejected the retired signer and accepted the replacement alone. |

## Scope and reproducibility

These are isolated laboratory results. The owner accepts virtual HA for both RC and production. No physical host was powered down. The experiments do not establish site-specific recovery objectives or automated failover. S3 holds generic files and backups. Shared POSIX holds repositories and OCI. Commercial testing used the sandbox with non-fiscal documents. No production authorization, public signing key, deployment, release or tag is implied.

Use the tested source checkout and the original workflow artifact directories. Set GITHUB_SHA to the full source hash and GITHUB_RUN_ID to the numeric run ID. Run `python -O scripts/qualify_rc.py EVIDENCE NEW_OUTPUT` with a fresh destination. Compare its contents byte for byte with the archived qualification directory. The packages are required for replay. Only hashes of test identifiers and aggregate results are retained from JUnit.

## Esito e limiti

Tutti i 13 job della CI sono passati. La verifica locale ha riprodotto i rapporti e confermato i tre pacchetti originali. I 24 test rinviati dalla suite generale hanno trovato riscontro nelle prove dedicate. Il laboratorio ha verificato la perdita della VM primaria, la partizione e il fencing virtuale. L’HA fisica resta facoltativa. Il ripristino a scritture ferme non ha perso oggetti confermati.

I 48 passaggi di installazione, aggiornamento, ritorno alla versione precedente e nuovo aggiornamento hanno usato chiavi temporanee. Il profilo commerciale è limitato alla simulazione. La pubblicazione e il passaggio in produzione richiedono decisioni separate.

## Package SHA-256

- `packsphere-deb/packsphere_0.1.0-330_amd64.deb` · `5ab3dd6e1387e1ebb36b2847cd4c018ed6f0cc2627eecbc9c4aca007bc0aecbc`
- `packsphere-debian13/packsphere-debian13.deb` · `e50042c93de30a54036992d9b6effee46733d72a58cdb8aae5a3a3c0a19f52d7`
- `packsphere-rpm/packsphere-0.1.0-330.x86_64.rpm` · `1dd93b2767e3cff31b3c72403d3e62b68d1c6ab50ed4e042a767d2527a86d65f`
