# PackSphere r328 · 24 December 2026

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
| OCI | ORAS 1.2.3, crane 0.20.3 and Skopeo 1.18.0 on loopback HTTPS. Private publication and retrieval, public visibility and revocation, referrers, retention, recovery and 129 MiB HTTPS transfer. | Tested subset. Docker, Podman, Apptainer and upstream conformance remain open. |
| Administration | Chromium session tests in separate runs for 13 pages, English and Italian, narrow layout, dark theme, APT rollback, credentials, lifecycle, backup verification and mirror reports. | Restore requires the isolated CLI. No exhaustive device or localization matrix. |
| Sandbox | Browser exercised seven events and JSON download. After fixing duplicate delivery contention, 44 targeted tests passed including concurrent callbacks on SQLite and PostgreSQL, ordering, signature, audit rollback and discrepancy detection. | Built-in simulator and signed fixture protocol only. No charges, fiscal submission, live provider, bank reconciliation or use of real data. |
| Capture | PostgreSQL 16.2, local POSIX storage and Garage 2.1.0. Worker locks and HTTP contention for file, OCI, job admission and settings. A restore after a lost S3 response recovered both application objects. | One host with two sample objects. Measured 3.112 s capture and 11.455 s restore to reads on one run. These figures are not site objectives. |
| Installation | Compose profiles and HA wizard outputs checked. Migration plan through 0016, interrupted upgrade rollback and repeat/concurrent upgrade in isolated schemas. Twelve revised PDF manuals validated. | No deployment or production signature. The HA manifests require external PostgreSQL, a shared POSIX volume and independent scheduling domains. |

## Reproduce

Run `python .handoff/validate.py`, `python -O scripts/check_release.py`, `ruff check .`, `python scripts/build_manuals.py --check` and `python -m pytest --cov=packsphere --cov-fail-under=70` with the development dependencies. The regular suite skips tests that need a dedicated environment. Use the independent PostgreSQL, registry and browser jobs in [CI](../../../.github/workflows/ci.yml) and the [isolated laboratory protocol](../../../tests/lab/README.md) for those tests. The laboratory uses disposable data only.

The [HA workflow on 957a98c](https://github.com/desalvo/packsphere/actions/runs/51588788656) passed all three jobs. Independently verify site restoration and retain operational safeguards for non-cooperating writers. Review the remaining [weighted criteria](../../PRODUCT_COMPLETION_BASELINE_V1.json). Repository and OCI storage remains POSIX. Generic files and backups support S3. Retain the early channel pending acceptance.

## Italiano

Il laboratorio ha verificato le funzioni applicative, il blocco dei processi cooperanti e il ripristino di un file e un blob OCI. Le istanze condividono l'host. La prova virtuale di perdita del nodo, partizione di rete e fencing soddisfa i requisiti HA per RC e produzione. Le prove su apparati fisici sono facoltative. Il ripristino di sito resta separato. La matrice dei client OCI è parziale. Il simulatore commerciale è isolato, i documenti sono NON_FISCAL e non sono previsti incassi o invii reali. Nessun tag, rilascio o deploy.
