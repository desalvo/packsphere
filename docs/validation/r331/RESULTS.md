# PackSphere 0.1.0 r331 · Release candidate

All 13 jobs passed on [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451), including RC qualification. Local replay verified every archived report and matched all three package digests.

[Source](https://github.com/desalvo/packsphere/commit/9fca6b8747218507d1e0d9a64840bce1b5c1c772) · [Qualification](qualification/qualification.json) · [Test matrix](../../PRODUCT_ACCEPTANCE.json) · [Scope](../../PRODUCT_STATUS_R331.md)

| Check | Result |
| --- | --- |
| General suite | 1779 passed with 78.67% coverage. All 29 deferred cases matched successful dedicated cases by identifier. Group totals overlap. |
| Source integrity | Three Gitleaks passes on tracked content, extracted PDF text and changes since the cleanup baseline. Clean Ruff and 12 verified manuals. |
| [Database](qualification/cases-database.json) | 48 passed including termination after file and directory fsync, around metadata commit, after the audit outcome and during outbox delivery and retry. |
| [Console and mount](qualification/cases-browser.json) | 15 passed. 13 console screens in both languages, operator diagnostics, APT rollback, scoped WebDAV and actual read-only FUSE mount. |
| [Primary loss](qualification/crash.json) and [partition](qualification/fence.json) | Four guest boots. Both scenarios preserved and completed 2/2 jobs. Duplicate completion and stale writers were refused. Manual promotion took 1.532 and 1.379 seconds respectively. Lease expiration was accelerated after a live lease check. |
| [Disaster recovery](qualification/site-recovery.json) | Two cold restores on one runner with writes paused. Recovered 2/2 and 4/4 acknowledged objects in 2.1447 and 2.5546 seconds, with two new verified writes per target. |
| [OCI Distribution](qualification/conformance.json) | All 73 applicable cases passed with 6 reviewed conditional skips. ORAS, crane, Skopeo, Docker, Podman, Apptainer and a 129 MiB HTTPS transfer were tested. |
| [Runtime](qualification/runtime.json) | Private payload and byte accounting survived Docker and Podman restarts and Kubernetes pod replacement on PostgreSQL and PVC storage. |
| [S3](qualification/cases-storage.json) | 6 passed. PostgreSQL and Garage stored actual APT and RPM publications, recovered package bytes and metadata on empty roots, restored OCI state and rejected conflicting writers and corrupted objects. |
| [Paid plans](../../OPERATIONS_R331_EN.md) | Free default and admin switch in both languages. SQLite and PostgreSQL simulated the HTTPS boundary. Timestamped and signed Stripe events were deduplicated and reconciled with current subscription state. No external provider verification. |
| XML export | FPA12 and FPR12 test documents passed pinned XSD 1.2.3 checks. Unreviewed and void drafts, stale reviews and inconsistent amounts were refused. No SdI transmission. |
| Native clients | 64 steps across Ubuntu 24.04, Debian 13, Rocky Linux 9 and 10. Each started from r327, r328, r329 and r330. APT and RPM trust stores accepted the overlap, rejected the retired signer and accepted the replacement alone. |

## Scope and reproducibility

These are isolated laboratory results. The owner accepts virtual HA for both RC and production. No physical host was powered down. The experiments do not establish site-specific recovery objectives or automated failover. The default POSIX profile and the opt-in S3 registry have different recovery requirements. A SQL catalog and a private checkout are necessary in the S3 profile. No live API call or payment took place. No production authorization, public signing key, deployment, release or tag is implied.

Use the tested source checkout and the original workflow artifact directories. Set GITHUB_SHA to the full source hash and GITHUB_RUN_ID to the numeric run ID. Run `python -O scripts/qualify_rc.py EVIDENCE NEW_OUTPUT` with a fresh destination. Compare its contents byte for byte with the archived qualification directory. The packages are required for replay. Only hashes of test identifiers and aggregate results are retained from JUnit.

### Recheck the original build offline

Extract the workflow artifacts into separate directories named after each artifact under the same evidence root. In a checkout of the qualified commit, point EVIDENCE to that root and ARCHIVE to this report’s qualification directory. The destination must be new.

```bash
set -eu
export GITHUB_SHA=9fca6b8747218507d1e0d9a64840bce1b5c1c772
export GITHUB_RUN_ID=51667405451
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
work=$(mktemp -d)
python -O scripts/qualify_rc.py "${EVIDENCE:?}" "$work/result"
diff -rq "${ARCHIVE:?}" "$work/result"
```

Per ripetere la verifica, estrarre ogni artefatto della stessa esecuzione in una cartella omonima sotto EVIDENCE. Impostare ARCHIVE sulla cartella qualification accanto a questo rapporto. Eseguire i comandi sul commit qualificato. Il confronto deve terminare con codice zero. Lo ZIP della candidata contiene i tre pacchetti e i rapporti finali. Per ripetere il processo completo servono anche gli artefatti intermedi della CI.

## Esito e limiti

Tutti i 13 job della CI sono passati. La verifica locale ha riprodotto i rapporti e confermato i tre pacchetti originali. I 29 test rinviati dalla suite generale hanno trovato riscontro nelle prove dedicate. Il laboratorio ha verificato la perdita della VM primaria, la partizione e il fencing virtuale. L’HA fisica resta facoltativa. Il ripristino a scritture ferme non ha perso oggetti confermati.

I 64 passaggi di installazione, aggiornamento, ritorno alla versione precedente e nuovo aggiornamento hanno usato chiavi temporanee. Stripe è stato verificato con risposte simulate in modalità test. I due esempi XML superano la validazione XSD 1.2.3. Nessuna firma o trasmissione allo SdI. La pubblicazione e il passaggio in produzione richiedono decisioni separate.

## Package SHA-256

- `packsphere-deb/packsphere_0.1.0-331_amd64.deb` · `e364674523eec71d47fbe6064044c59ffac8d5c0749ba867003fac3751319faf`
- `packsphere-debian13/packsphere-debian13.deb` · `308bfc1eb228e153cab1fe9890fe227f334d86d9802f910a25704721339d47fa`
- `packsphere-rpm/packsphere-0.1.0-331.x86_64.rpm` · `797f74b61c1cda9f99dfd02545cb4b6e3aa62fa1dbd6de90d6319c7740247de7`
