# PackSphere r328 · 24 December 2026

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

For production qualification, independently verify loss of a host, a network partition, fencing of non-cooperating writers and site restoration. Review the remaining [weighted criteria](../../PRODUCT_COMPLETION_BASELINE_V1.json). Repository and OCI storage remains POSIX. Generic files and backups support S3. Retain the early channel pending acceptance.

## Italiano

Il laboratorio ha verificato le funzioni applicative, il blocco dei processi cooperanti e il ripristino di un file e un blob OCI. Le istanze condividono l'host. Restano da provare perdita di un nodo indipendente, partizione di rete, esclusione dei client esterni e ripristino di sito. La matrice dei client OCI è parziale. Il simulatore commerciale è isolato, i documenti sono NON_FISCAL e non sono previsti incassi o invii reali. Nessun tag, rilascio o deploy.
