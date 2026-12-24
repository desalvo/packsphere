# PackSphere r328 · 24 December 2026

### r328 · Isolated acceptance on [`049eb45`](https://github.com/desalvo/packsphere/actions/runs/51596932319)

All eight jobs passed. The general suite passed 1,735 tests with 79.31% coverage and skipped 12 cases that require dedicated environments. **Product estimate 85.0%**. 164.9 of 194 planning points, up 4.9 from the previous 160. Only B17, B20 and B36 changed, based on their documented lab criteria. The v1 model retains all 24 capabilities and 41 weighted objectives. The early channel and the virtual HA decision are unchanged. See [the verified reports](qualification/evidence.json).

| Objective | Result |
| --- | --- |
| [B17 · Disaster recovery](../../SITE_RECOVERY.md) | Both cold recoveries passed on one host. Restored 2/2 and 4/4 acknowledged objects in 2.6261 s and 2.3848 s, with no writes lost under quiescence. Strict verification accepted all five DR rows. Lab objectives only. |
| [B20 · Registry](../../OCI_LIFECYCLE.md) | OCI Distribution 1.1.1 passed all 73 applicable cases with six conditional skips. Docker 28.0.4, Podman 4.9.3 and Apptainer 1.6.1 completed an authenticated image round trip. ORAS, crane and Skopeo also passed. |
| [B36 · Native upgrades](../../NATIVE_UPGRADES.md) | APT and DNF verified signed repositories and completed installation, upgrade, rollback and a second upgrade on Ubuntu 24.04, Debian 13, Rocky Linux 9.9 and 10.2. The tests used a rebuilt r327 baseline and r328 with SQLite in x86-64 containers. PostgreSQL ran separately. |

The evidence covers an isolated lab. Production recovery objectives, provider-specific controls and release signing are separate.

### Esiti sul commit [`049eb45`](https://github.com/desalvo/packsphere/actions/runs/51596932319)

| Prova | Risultato nel laboratorio |
| --- | --- |
| DR | Ripristinati 2/2 oggetti sul sito alternativo in 2,6261 s e 4/4 al rientro in 2,3848 s. Due nuove scritture verificate dopo ciascun passaggio. Scritture sospese durante l'acquisizione, nessuna perdita nei dati confermati. |
| OCI | 73 prove superate, 6 salti condizionali previsti, nessun errore. Login sul registro privato, pubblicazione con Docker, trasferimento con Podman e confronto del contenuto estratto dal SIF di Apptainer. |
| Pacchetti | Su ciascuna delle quattro piattaforme sono riuscite l'installazione della r327, la migrazione alla r328, il ritorno alla r327 insieme ai dati salvati e una seconda migrazione alla r328. |

La prova DR utilizza processi e storage distinti sullo stesso host. Tempi e perdita di dati misurati sul campione non stabiliscono gli obiettivi di esercizio. I pacchetti sono stati collaudati con chiavi di prova e SQLite in contenitori x86-64. PostgreSQL è coperto separatamente. La verifica della suite OCI non conferisce una certificazione esterna.

### Archived evidence

The [index](qualification/evidence.json) binds the run, jobs and artifact digests to the six extracted JSON files. Use the original commit when reproducing a report. The lab manifest is unsigned and subject to expiry.

- [DR report](qualification/site-recovery.json) and [five-check manifest](qualification/dr-evidence.json)
- [OCI Distribution cases](qualification/conformance.json) and [client versions and payload digest](qualification/oci-clients.json)
- [APT transactions](qualification/packsphere-upgrade-deb.json) and [DNF transactions](qualification/packsphere-upgrade-rpm.json)

### Earlier checkpoints

### r328 · Site recovery, OCI and native upgrades

The [previous workflow](https://github.com/desalvo/packsphere/actions/runs/51592525031) passed all six jobs on `356851a`. The current workflow adds the following evidence for the triggering commit. Check the corresponding job result before accepting a report.

| CI artifact | What to verify |
| --- | --- |
| `site-recovery` | Two cold restores including return to a rebuilt origin, acknowledged writes, measured recovery time, configuration and writer exclusion. All processes share a disposable host. |
| `oci-conformance`, `oci-clients` | Pinned upstream Distribution 1.1.1 results and an image transferred through Docker and Podman into an Apptainer SIF. |
| `packsphere-upgrade-deb`, `packsphere-upgrade-rpm` | Signed repository checks and r327 → r328 → r327 → r328 with application reads on Ubuntu 24.04, Debian 13, Rocky 9 and Rocky 10.2. |

See the [site recovery drill](../../SITE_RECOVERY.md), [OCI checks](../../OCI_LIFECYCLE.md) and [native upgrade matrix](../../NATIVE_UPGRADES.md) for the scope of the isolated CI labs. Per le prove isolate in CI consultare [ripristino di sito](../../SITE_RECOVERY.md), [verifiche OCI](../../OCI_LIFECYCLE.md) e [aggiornamenti nativi](../../NATIVE_UPGRADES.md).

### r328 · VM evidence and mirror history

[Virtual HA lab](https://github.com/desalvo/packsphere/actions/runs/51587991207) passed all three jobs on `ad9f224`. [The archived reports](../../../tests/lab/virtual/RESULTS.md) cover virtual network isolation and guest loss. Each pair recovered both acknowledged jobs once. The [HA decision](../../../tests/lab/virtual/README.md) accepts both scenarios for RC and production. Physical testing is optional.

[Quality and packages](https://github.com/desalvo/packsphere/actions/runs/51587991206) passed PostgreSQL and quality at 79.10% coverage. Chromium found a dropped Preview click after saving mirror settings. Packaging was skipped. The new regression holds the history response until it checks that Preview cannot accept a click, then verifies the first preview POST and the authenticated download. It failed before the fix and passed locally with the list and job history rendered together. Check both workflow runs for the commit containing this change. No change to release channel or completion points.

### r328 · Follow-up after the first workflow

r328 follow-up preserves navigation during a workspace or language refresh, restores the initial loading status, isolates anonymous Skopeo authentication and checks revocation for direct SQL and S3 clients.

[The first workflow](https://github.com/desalvo/packsphere/actions/runs/51580099298) on `6598e76` failed a loading-state assertion, two navigation scenarios and anonymous access to the runner's default Skopeo credential path. After correction, the affected local checks passed. The [lab protocol](../../../tests/lab/README.md) now checks an existing database session, reconnection, old S3 key rejection and replacement writes. These checks cover unprivileged clients on one host. For the complete regression and package outcome inspect the workflow on this checkpoint.

Local reruns passed two affected browser scenarios, eight API and UI regressions and four registry tests. The [PostgreSQL record](postgres-failover.json) shows two jobs preserved and the replacement role working after the prior session lost INSERT and LOGIN permissions. An independent S3 client received HTTP 403 twice for the old key, including after the replacement wrote the next version. Active transactions, privileged writers, stale POSIX handles and split-brain prevention are still outside this demonstration.

The [last r327 run](https://github.com/desalvo/packsphere/actions/runs/51574081812) passed all five jobs on `4b9f8b1`. Its 1,614 tests, 78.69% coverage and signed lab installation checks describe r327. For the full r328 regression, package and container results, use the Quality and packages run attached to the commit containing this record.

## Functional evidence

| Area | Observed on the development checkout | Boundary |
| --- | --- | --- |
| Accounts and files | Revocation across user, CI, DAV, SSH and OCI access. Concurrent guarded replacement, restoration, trash expiry, shared digest purge in Garage, ownership transfers and retirement. | Retained backups or bucket versions may outlive application retention. |
| OCI | ORAS 1.2.3, crane 0.20.3 and Skopeo 1.18.0 on loopback HTTPS. Private publication and retrieval, public visibility and revocation, referrers, retention, recovery and 129 MiB HTTPS transfer. | For the additional client matrix and Distribution results see the qualified source above. |
| Administration | Chromium session tests in separate runs for 13 pages, English and Italian, narrow layout, dark theme, APT rollback, credentials, lifecycle, backup verification and mirror reports. | Restore requires the isolated CLI. No exhaustive device or localization matrix. |
| Sandbox | Browser exercised seven events and JSON download. After fixing duplicate delivery contention, 44 targeted tests passed including concurrent callbacks on SQLite and PostgreSQL, ordering, signature, audit rollback and discrepancy detection. | Built-in simulator and signed fixture protocol only. No charges, fiscal submission, live provider, bank reconciliation or use of real data. |
| Capture | PostgreSQL 16.2, local POSIX storage and Garage 2.1.0. Worker locks and HTTP contention for file, OCI, job admission and settings. A restore after a lost S3 response recovered both application objects. | One host with two sample objects. Measured 3.112 s capture and 11.455 s restore to reads on one run. These figures are not site objectives. |
| Installation | Compose profiles and HA wizard outputs checked. Migration plan through 0016, interrupted upgrade rollback and repeat/concurrent upgrade in isolated schemas. Twelve revised PDF manuals validated. | No deployment or production signature. The HA manifests require external PostgreSQL, a shared POSIX volume and independent scheduling domains. |

## Reproduce

Run `python .handoff/validate.py`, `python -O scripts/check_release.py`, `ruff check .`, `python scripts/build_manuals.py --check` and `python -m pytest --cov=packsphere --cov-fail-under=70` with the development dependencies. The regular suite skips tests that need a dedicated environment. Use the independent PostgreSQL, registry and browser jobs in [CI](../../../.github/workflows/ci.yml) and the [isolated laboratory protocol](../../../tests/lab/README.md) for those tests. The laboratory uses disposable data only.

The [HA workflow on 957a98c](https://github.com/desalvo/packsphere/actions/runs/51588788656) passed all three jobs. Repeat site restoration against the operational objectives of each deployment and retain controls for non-cooperating writers. Review the remaining [weighted criteria](../../PRODUCT_COMPLETION_BASELINE_V1.json). Repository and OCI storage remains POSIX. Generic files and backups support S3. Retain the early channel pending acceptance.

## Italiano

Il laboratorio ha verificato le funzioni applicative, il blocco dei processi cooperanti e il ripristino di un file e un blob OCI. Le istanze condividono l'host. La prova virtuale di perdita del nodo, partizione di rete e fencing soddisfa i requisiti HA per RC e produzione. Le prove su apparati fisici sono facoltative. Le misure di ripristino si riferiscono al carico sintetico sul runner. La prova OCI riguarda i client, le versioni e il profilo indicati nei rapporti. Il simulatore commerciale è isolato, i documenti sono NON_FISCAL e non sono previsti incassi o invii reali. Nessun tag, rilascio o deploy.
