# PackSphere 0.1.0 r330 · Product assessment

## What the estimate means

The [qualified source](validation/r330/RESULTS.md) passed all 13 jobs on [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372). The [v1 planning model](PRODUCT_COMPLETION_BASELINE_V1.json) retains all 24 capabilities, 41 objectives and 194 points. The estimate rose from 166.30 points on r329 to 176.65 in local r330 checks and **177.75 points (91.6%)** after CI. The additional 1.10 points cover C10, B14, B15, B23 and B32. The residual 16.25 points remain visible for historical comparisons. The agreed RC profile covers all 65 objectives within the boundaries below.

| Remaining v1 work | Points | Decision or limit |
| --- | ---: | --- |
| B16, B18 | 7.00 | Physical host tests remain in the historical model. Virtual HA satisfies the agreed RC and production criterion. |
| B19 | 5.00 | The current profile stores files and backups in S3 and repositories and OCI data on POSIX. Native S3 for those repositories is outside this implementation. |
| B39, B40 | 4.25 | Sandbox subscriptions, callbacks, reconciliation and non-fiscal previews only. Live settlement and fiscal submission remain excluded. |

## Initial local results before the added CI probes

The [initial local summary](validation/r330/local-tests.json) predates the final CI checks. See [the final report](validation/r330/RESULTS.md) for all results on the tested commit.

- The general suite passed 1,766 tests at 79.39% coverage. All 17 skipped cases passed in dedicated suites. Counts overlap across groups.
- The database group passed 37 tests. All 70 registered HTTP mutations and six read namespaces were blocked during capture. Outside capture each unauthenticated mutation had a recorded outcome and, when required, its own preceding intent. Concurrent acknowledgement produced one success, one conflict and one business audit record.
- [PostgreSQL failover](validation/r330/postgres-failover.json) preserved both jobs on one host. The old session could no longer renew, finish or publish. [Cold recovery](validation/r330/site-recovery.json) restored 2/2 and 4/4 objects in 2.795 and 3.8137 seconds with writes paused. The Garage tests also exercised credential revocation and resumption after a lost write confirmation.
- ORAS, crane, Skopeo and the HTTPS transfer suite passed five cases including a 129 MiB layer. The browser and client group passed 12 tests including APT rollback, rclone, report downloads and 13 console screens in both languages.
- The source distribution and wheel built locally. The wheel check matched all 114 runtime files and rejected a build missing raw revision metadata. Optimized PDF checks passed for all 12 manuals. Promtool accepted both rules.

## Operations

An administrator can filter GET /api/admin/jobs by status and page with an exclusive before ID and a limit of 1–100. The default is the latest 100. POST /api/admin/jobs/{job_id}/acknowledge records an investigated direct failure without retrying it. Only queued jobs may be cancelled. Worker failures retain the normal retry path. Acknowledged jobs retain their error, attempt count and completion time.

Load [the rule file](../monitoring/prometheus-rules.yaml) into Prometheus and use the scrape job name packsphere. Protect the authenticated /metrics route with TLS. Six active alert gauges use fixed labels. The rules wait two minutes before raising a persistent condition or a missing scrape target. Test notification routing at the target site.

The [check matrix](PRODUCT_ACCEPTANCE.json) lists required test modules. The workflow retains only module names and hashes of case identifiers. A missing group, foreign source, failed dedicated case or unmatched skip blocks [qualification](RC.md). Module coverage alone does not establish full acceptance. The independent OCI, HA, DR, signed package and runtime checks remain mandatory.

## Stato del prodotto

La stima globale passa da 166,30 punti nella r329 a 176,65 nei test locali della r330 e a **177,75 su 194 (91,6%)** dopo la CI. Dei 16,25 punti residui nel modello storico, 7 riguardano il collaudo fisico facoltativo, 5 lo storage S3 nativo dei repository e 4,25 i servizi commerciali reali. Il profilo RC prevede HA virtuale, storage ibrido e commercio simulato. Le verifiche coprono 65 obiettivi.

Consultare il [rapporto di qualificazione](validation/r330/RESULTS.md) e la [guida operativa](OPERATIONS_R330_IT.md) prima di installare. La qualificazione non autorizza la pubblicazione o il passaggio in produzione.

## Additional acceptance tests

A fresh PostgreSQL schema isolates each interruption. The parent waits for a checkpoint in its own child, verifies that exclusive capture cannot start, terminates the child and waits for PostgreSQL to release the lock. The upload checkpoints follow file and directory fsync, the business audit flush, commit and final HTTP outcome. A new API instance checks data visibility, ledger and outbox cardinality, missing outcomes and duplicate review. Separate workers stop after a successful delivery flush or a retry flush. Their next run must recover one pending row exactly once.

The browser job requires a real read-only FUSE mount on a temporary runner path, including a scoped directory listing, read, seek, refused unlink and unmount. The console test exercises each configured server error hint in English and Italian and checks that unknown diagnostics remain private. The qualification job requires the specific case identifiers independently of job totals.

Le nuove prove interrompono solo i processi figli del laboratorio. Controllano cinque punti della scrittura HTTP e due transizioni del worker, il recupero del lock e la verifica delle operazioni sospese. La CI richiede anche il mount FUSE in sola lettura su una directory temporanea e le traduzioni dei messaggi diagnostici. Nessun sistema fisico viene spento.
