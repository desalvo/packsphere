# PackSphere 0.1.0 · Stable build r333

## First stable release · 25 December 2026

[Download v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) · [Checksums](validation/r333/release/SHA256SUMS) · [Proxmox setup](../packaging/proxmox/README.md) · [Verified assets](validation/r333/release/published.json)

Use `docker pull ghcr.io/desalvo/packsphere:0.1.0` for Linux amd64 or arm64. For Proxmox VE, select the Debian 13 amd64 CT template. Native Ubuntu 24.04 and Debian 13 use distinct DEBs. One RPM supports Rocky Linux 9 and 10 with Python 3.12. All [17 release jobs](https://github.com/desalvo/packsphere/actions/runs/51802762004) passed on the tagged commit.

## Prima versione stabile · 25 dicembre 2026

[Scarica v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) · [Impronte](validation/r333/release/SHA256SUMS) · [Guida Proxmox](../packaging/proxmox/README.md) · [File verificati](validation/r333/release/published.json)

Per Linux amd64 e arm64 eseguire `docker pull ghcr.io/desalvo/packsphere:0.1.0`. Per Proxmox VE usare il template CT Debian 13 amd64. Ubuntu 24.04 e Debian 13 richiedono DEB distinti. Un solo RPM supporta Rocky Linux 9 e 10 con Python 3.12. Tutti i [17 job della release](https://github.com/desalvo/packsphere/actions/runs/51802762004) sono riusciti sul commit del tag.

**Stable build · 100% · 194/194.** All 13 jobs passed on [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). [Verified results, audits and package checksums](validation/r333/RESULTS.md). Deployment is a separate operation.

**Build stabile · 100% · 194/194.** Tutti i 13 job sono passati su [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). [Risultati, audit e impronte dei pacchetti](validation/r333/RESULTS.md). Consultare la pagina della release per lo stato della distribuzione.

Prepare and verify this build with [release notes](RELEASE_0.1.0.md) and [manuals](MANUALS.md). Check the release page for distribution status. Check the matching qualification artifact for all 65 objectives, coverage, VM failover, fencing and package digests. The free default, simulated Stripe tests and local XML scope remain unchanged.

## Revision history

# PackSphere 0.1.0-r332 · RC

**Product v2 · 100% · 194/194.** All 13 jobs passed on [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Verified results and package checksums](validation/r332/RESULTS.md). Multi-node VM trials and offline commercial checks satisfy the agreed criteria. No production authorization.

**Prodotto v2 · 100% · 194/194.** Tutti i 13 job sono passati su [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Risultati e checksum](validation/r332/RESULTS.md). HA e fencing su VM, Stripe simulato ed esportazione XML offline soddisfano i criteri concordati. La messa in produzione resta separata.

[Product profile v2](PRODUCT_COMPLETION_V2.json) keeps all 65 objectives and 194 points. Qualification requires multi-node VM failover and fencing, a free default, simulated Stripe flows without provider credentials and offline validation of both FatturaPA profiles. Check the matching CI run and its qualification.json before selecting a package. [Operator notes](OPERATIONS_R332_EN.md) · [Acceptance](PRODUCT_STATUS_R332.md)

# PackSphere 0.1.0-r331 · RC

The [r331 qualification](validation/r331/RESULTS.md) passed on [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451). The release candidate covers 65 objectives within the documented server profile. Paid plans start disabled. S3 registry storage and Stripe test checkout are opt-in. XML export is offline. The original global estimate is 95.2%. Check the source commit and SHA-256 of each package before installation. See the [operations guide](OPERATIONS_R331_EN.md) and [scope](PRODUCT_STATUS_R331.md).

Free by default. Optional Stripe test checkout, offline FatturaPA XML and S3-backed package repositories and OCI require explicit configuration or operator action. [Operations](OPERATIONS_R331_EN.md) · [Scope](PRODUCT_STATUS_R331.md) · [Manuals](MANUALS.md). Require RC qualification on the selected commit. Earlier sections refer to their respective releases.

## PackSphere 0.1.0-r330 · RC

The [r330 qualification](validation/r330/RESULTS.md) passed on [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372). The release candidate covers 65 objectives within the documented server profile. It uses virtual HA, hybrid storage and a commercial sandbox. The original global estimate is 91.6%. Check the source commit and SHA-256 of each package before installation. See the [operations guide](OPERATIONS_R330_EN.md) and [scope](PRODUCT_STATUS_R330.md).

## PackSphere 0.1.0-r329 · RC

All 13 jobs passed on [ca95f7c](https://github.com/desalvo/packsphere/actions/runs/51614273500) including RC qualification. 1758 general tests passed at 79.36% coverage. The 13 environment-specific cases ran in the dedicated jobs. The three Gitleaks scans returned no matches. Both VM scenarios finished both jobs exactly once. Cold restores recovered 2/2 and 4/4 acknowledged objects in 2.3481 and 3.2826 seconds on one runner. The OCI suite passed 73 cases with six conditional skips. All 32 APT and DNF steps passed from r327 and r328. Private data and byte counts survived Docker, Podman and Kubernetes restarts. [Reports](validation/r329/RESULTS.md)

## PackSphere 0.1.0-r329 · RC

The rc channel now requires [RC qualification](RC.md) on the exact commit. Check the CI job and package digests before installation. Virtual HA and simulated commerce remain the agreed scope. See the [upgrade notes](OPERATIONS_R329_EN.md).

Product estimate 85.7%. 166.3 of 194 planning points for the unchanged global v1 scope. B09–B13 meet the application accounting criteria. Historical physical HA and commercial extensions remain in v1. The release decision is separate and requires the current CI run.

## r328 · 24 December 2026

### r328 · Isolated acceptance on [`049eb45`](https://github.com/desalvo/packsphere/actions/runs/51596932319)

All eight jobs passed. The general suite passed 1,735 tests with 79.31% coverage and skipped 12 cases that require dedicated environments. **Product estimate 85.0%**. 164.9 of 194 planning points, up 4.9 from the previous 160. Only B17, B20 and B36 changed, based on their documented lab criteria. The v1 model retains all 24 capabilities and 41 weighted objectives. The early channel and the virtual HA decision are unchanged. See [the verified reports](validation/r328/qualification/evidence.json).

| Objective | Result |
| --- | --- |
| [B17 · Disaster recovery](SITE_RECOVERY.md) | Both cold recoveries passed on one host. Restored 2/2 and 4/4 acknowledged objects in 2.6261 s and 2.3848 s, with no writes lost under quiescence. Strict verification accepted all five DR rows. Lab objectives only. |
| [B20 · Registry](OCI_LIFECYCLE.md) | OCI Distribution 1.1.1 passed all 73 applicable cases with six conditional skips. Docker 28.0.4, Podman 4.9.3 and Apptainer 1.6.1 completed an authenticated image round trip. ORAS, crane and Skopeo also passed. |
| [B36 · Native upgrades](NATIVE_UPGRADES.md) | APT and DNF verified signed repositories and completed installation, upgrade, rollback and a second upgrade on Ubuntu 24.04, Debian 13, Rocky Linux 9.9 and 10.2. The tests used a rebuilt r327 baseline and r328 with SQLite in x86-64 containers. PostgreSQL ran separately. |

The evidence covers an isolated lab. Production recovery objectives, provider-specific controls and release signing are separate. The following entries describe earlier checkpoints.

### r328 · Site recovery, OCI and native upgrades

The [previous workflow](https://github.com/desalvo/packsphere/actions/runs/51592525031) passed all six jobs on `356851a`. The current workflow adds the following evidence for the triggering commit. Check the corresponding job result before accepting a report.

| CI artifact | What to verify |
| --- | --- |
| `site-recovery` | Two cold restores including return to a rebuilt origin, acknowledged writes, measured recovery time, configuration and writer exclusion. All processes share a disposable host. |
| `oci-conformance`, `oci-clients` | Pinned upstream Distribution 1.1.1 results and an image transferred through Docker and Podman into an Apptainer SIF. |
| `packsphere-upgrade-deb`, `packsphere-upgrade-rpm` | Signed repository checks and r327 → r328 → r327 → r328 with application reads on Ubuntu 24.04, Debian 13, Rocky 9 and Rocky 10.2. |

See the [site recovery drill](SITE_RECOVERY.md), [OCI checks](OCI_LIFECYCLE.md) and [native upgrade matrix](NATIVE_UPGRADES.md) for the scope of the isolated CI labs. Per le prove isolate in CI consultare [ripristino di sito](SITE_RECOVERY.md), [verifiche OCI](OCI_LIFECYCLE.md) e [aggiornamenti nativi](NATIVE_UPGRADES.md).

### HA accepted for release candidates and production · 24 December 2026

The owner accepts the [virtual HA workflow](../tests/lab/virtual/README.md) for RC and production. Both HA criteria passed on `957a98c` in [three HA jobs](https://github.com/desalvo/packsphere/actions/runs/51588788656). [All six general jobs](https://github.com/desalvo/packsphere/actions/runs/51588788611) passed, including 1,706 general tests, dedicated coverage for 12 skipped cases and nine Chromium scenarios. Hardware tests are optional. This decision supersedes earlier physical test requirements in the historical checkpoints. Keep operational fencing in place for writers outside PackSphere.

Use the new `ha-acceptance` artifact for the two HA checks only. The remaining production checks are unchanged. The channel stays early and the v1 estimate stays at 160/194 (82.5%). Site recovery, broader OCI compatibility and native upgrade verification remain separate.

r328 adds file and OCI lifecycle, authenticated streaming replication, SFTP and DAV virtual access, user and credential revocation, shared job admission, audit, capture guards, HA templates, bilingual administration and an isolated subscription and invoice simulator.

**Earlier estimate 82.5%** (160/194, previously 114.85/194). Model v1 retains all 24 capabilities and 41 weighted objectives, including the unimplemented S3-native registry, commercial production operations and optional hardware testing. The user authorized local tests and simulated commercial actions only. The channel stays early. No tag, release or production deployment.

[The r327 baseline](https://github.com/desalvo/packsphere/actions/runs/51574081812) passed all five jobs on `4b9f8b1`, including the Rocky 10.2 DNF post-install check. The r328 working tree passed local migrations, recovery, three OCI clients, Paramiko, browser workflows, signed sandbox retries and manual checks. Verify the Quality and packages run on the commit containing this checkpoint for the full results. See [test evidence](validation/r328/RESULTS.md), [upgrade instructions](OPERATIONS_R328_EN.md), [commercial sandbox](COMMERCIAL_SANDBOX.md), [Italian manual](OPERATIONS_R328_IT.md) and [backlog](DEVELOPMENT_BACKLOG.json).

Use the current workflow to verify the three lab reports above. Keep external environments and real payments untouched without explicit authorization. GitHub main remains authoritative.

### Prior checkpoints

## r327 · 2026-12-24 · Previous checkpoint

### Single-host validation · r327

[All five CI jobs passed on c9daa7e](https://github.com/desalvo/packsphere/actions/runs/51571778828). The general suite passed 1,614 tests with 78.69% coverage. The five skipped cases passed in the dedicated integration job. Package tests covered a signed APT update, signed RPM metadata, installed API and CLI, and the Docker publisher tools.

The local lab verified that a synchronous enqueue waited during the WAL interruption and through delayed replay. After promotion a fresh standby replicated both completed jobs and a new setting. Independent host loss, true network partitions, physical writer exclusion, site recovery and host-level platform acceptance remain open.

[The extended run on dd521d4](https://github.com/desalvo/packsphere/actions/runs/51573239990) passed quality, PostgreSQL, S3, Docker and strict APT retrieval. Rocky Linux 10.2 installed a private signed RPM via DNF. Verification after installation failed without a diagnostic. The updated package includes a full EUPL copy under /opt/packsphere for clients that omit documentation. This workflow compares it against source and reports each verification stage. Check the latest workflow for the final outcome. The downloadable packages carry no lab signatures. No release, tag or deployment.


r327 adds cross-protocol quotas, transactional usage and publication recovery, optional integrated storage, readiness, stricter transport and packaging checks, and PostgreSQL/Garage labs. Single-host gates passed. Full CI and multi-host qualification remain separate.

**Product estimate 59.2%** (114.85/194, weighted model v1, previously 85.82/194). The planning estimate includes optional work. The release channel remains early. No tag, release or deployment. [Baseline CI 50356747081](https://github.com/desalvo/packsphere/actions/runs/50356747081) passed all four jobs at `2b1b776`. Check the quality workflow on the commit containing this checkpoint for the exact r327 regression and packaging results.

Read [evidence and remaining gates](validation/r327/RESULTS.md), [migration notes](OPERATIONS_R327_EN.md), [quota rules](QUOTA_ACCOUNTING_EN.md), [metering](METERING.md) and [the lab protocol](../tests/lab/README.md). Next validate loss of an independent node, network partition, fencing of direct clients and native signed client installs. Use isolated targets only. GitHub main is authoritative. Follow AGENTS.md and .handoff/PROTOCOL.md.

### Earlier checkpoints

## GitHub r326 — 2026-12-18 Safe import cleanup

- Applied reviewed Ruff `F401/E401` safe fixes in 18 app/script files; all 18 Git SHA-1 hashes verified, 43 warnings removed, 359 remain.
- Preview 50350434841 completed with **1554 tests passed and 2 warnings**, exact GitHub CI after commit pending.
- Strict full Ruff, B08–B13, PostgreSQL/S3 and HA/DR acceptance gates remain open. No RC/production status promotion. 44.2% unchanged.

## GitHub checkpoint: shared test fixtures (2026-12-18)

- Refactored 43 tests importing the same `test_core.client` fixture to use `tests/conftest.py`. This addresses historical F811/F401 errors without suppressing Ruff.
- 18 focused local tests passed. Full GitHub CI/coverage, package builds and actual lint reduction on this commit **pending**.
- Planning completion remains 44.2% (85.82/194). No RC or infrastructure acceptance asserted.

## Fixture-safe F401 cleanup checkpoint (2026-12-18)

- 92 test source files imported with exact Git blob SHA match against preview 50354450929.
- 131 F401 findings eliminated, Ruff preview total 252 → 121; 1564 tests passed (2 warnings).
- Not a new functional capability; weighted completion remains 44.2% / 85.82 of 194 planning points.
- Release tags continue to require zero Ruff issues and B08–B13 plus live PostgreSQL/S3/HA/DR gates remain open.
- New exact commit CI pending; no RC tag or production deployment.
