# PackSphere 0.1.0-r327 · 24 December 2026

### Single-host validation · r327

[All five CI jobs passed on c9daa7e](https://github.com/desalvo/packsphere/actions/runs/51571778828). The general suite passed 1,614 tests with 78.69% coverage. The five skipped cases passed in the dedicated integration job. Package tests covered a signed APT update, signed RPM metadata, installed API and CLI, and the Docker publisher tools.

The local lab verified that a synchronous enqueue waited during the WAL interruption and through delayed replay. After promotion a fresh standby replicated both completed jobs and a new setting. Independent host loss, true network partitions, physical writer exclusion, site recovery and host-level platform acceptance remain open.

[The extended run on dd521d4](https://github.com/desalvo/packsphere/actions/runs/51573239990) passed quality, PostgreSQL, S3, Docker and strict APT retrieval. Rocky Linux 10.2 installed a private signed RPM via DNF. Verification after installation failed without a diagnostic. The updated package includes a full EUPL copy under /opt/packsphere for clients that omit documentation. This workflow compares it against source and reports each verification stage. Check the latest workflow for the final outcome. The downloadable packages carry no lab signatures. No release, tag or deployment.


The locally exercised scope is a single Linux host. Source parent [2b1b776](https://github.com/desalvo/packsphere/commit/2b1b7761fef4f71709d4ad214a43dc0e89d7b862) passed [CI 50356747081](https://github.com/desalvo/packsphere/actions/runs/50356747081). Consult the [quality workflow](https://github.com/desalvo/packsphere/actions/workflows/ci.yml) for the exact r327 commit, coverage and package results. Earlier workflow results apply only to their own commits.

| Area | Observed locally | Remaining scope |
| --- | --- | --- |
| B08–B13 | PostgreSQL 16.2 on loopback. Simultaneous HTTP file and OCI requests by the same user in two tenants produce one acceptance and one quota denial. The remaining CI allowance is enforced. Ledger/outbox replay, storage cursor, interrupted ASGI sends and pending publication recovery have regression tests. | See [accounting boundaries](../../METERING.md). Untracked changes, receipts beyond ASGI and historical owners without evidence remain outside these guarantees. |
| B14–B15 | A correlated audit pair fits the PostgreSQL 36-character column. During an exclusive capture a file upload returns 503 without creating an S3 object. Staging, POSIX rename, directory sync, metadata commit and cleanup are guarded when configured. | A complete mutation matrix and nonparticipating clients require more work. |
| B16–B18 | Two local PostgreSQL 16.2 instances with synchronous replay. Observed SyncRep during disconnection and delayed replay. Immediate primary stop, manual promotion in 0.257 seconds, two jobs preserved and completed. A new standby caught up from a fresh base backup. A stale token could neither renew nor finish nor publish. [Raw result](postgres-failover.json). | No independent machines, partition, physical isolation, automatic election or site-level RTO/RPO measurement. |
| Restore | PostgreSQL dump and empty-target restore, POSIX snapshot, private synthetic Garage 2.1.0 source and destination buckets. Retry after a lost PUT acknowledgement reused the verified object. Both application reads matched the synthetic input, a 20,000-byte file and a 26,000-byte OCI layer. Final local capture took 1.107 seconds and restore through both reads took 4.609 seconds. | Data set and timing are specific to this run. No production endpoints, actual credentials, bucket encryption or independent sites. |
| B27–B28 | Migration 0010 upgraded small queue columns. The 80-character kind and 65,536-byte payload passed, both overflows failed. A rollback, drift detection and two simultaneous migration runners exercised 0011–0013 against r326-shaped tables. | No upgrade claim from arbitrary historic schemas. |
| B31–B35 | Authenticated mirror report tested in Chromium 158 via Playwright. Separate readiness and liveness, unavailable bucket and timeout tests. All 12 PDF manuals passed the optimized metadata and localized chapter checks. Ruff 0.17.8 reported zero diagnostics. | Native GUI and all-language review remains broader than the browser drill. |
| B02–B05, B36–B38 | Docker Compose 2.26.1 resolved all profiles including mirror. Wheel and sdist built with full EUPL-1.2 text. Wheel loaded outside checkout and reported r327 and ready. | See the latest workflow for the signed client checks. A full Rocky host, multi-node Kubernetes and external HTTPS registry login still need platform evidence. |

The dedicated PostgreSQL batch passed 14 tests, followed by one hybrid restore test. Some tests also run in the default suite using SQLite. Do not sum those counts. The browser test is opt-in. The scope model is an estimate based on 194 fixed points, including commercial and optional work. See the [scorecard](../../PRODUCT_COMPLETION_BASELINE_V1.json) and the [operating instructions](../../OPERATIONS_R327_EN.md).

## Riproduzione

Usare unicamente database temporanei. Le prove PostgreSQL creano schemi isolati. Per la prova S3 occorrono due database vuoti e due bucket separati come descritto nel [protocollo del laboratorio](../../../tests/lab/README.md). Le opzioni di connessione sono nel workflow. Le prove di ripristino usano dati sintetici e mantengono disattivata la riattivazione automatica.

```bash
python -m pip install -e '.[dev,s3]'
python .handoff/validate.py
python -O scripts/check_release.py
python -O scripts/build_manuals.py --check
ruff check .
python -m pytest --cov=packsphere --cov-fail-under=70
python tests/lab/postgres_failover.py --run
```

Per aggiornare un'installazione r326 seguire la [guida operativa](../../OPERATIONS_R327_IT.md). Il calcolo integrato richiede adesione esplicita. Rimangono aperte le prove su host indipendenti, blocco delle scritture esterne e ripristino di sito. La revisione resta nel canale early.
