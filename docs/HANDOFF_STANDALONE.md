### r333 · Share pinned invoice schemas with both Ruff previews and correct PDF refresh metadata

### 0.1.0 · Disambiguate the published OCI index from credential findings in handoff records

The [v0.1.0 release job](https://github.com/desalvo/packsphere/actions/runs/51802762004) passed 17/17 and the public artifacts remain unchanged. The follow-up [documentation scan](https://github.com/desalvo/packsphere/actions/runs/51805304634) flagged eight copies of the published OCI digest as generic-api-key.

Reproduced all eight matches against the release body and manifest. Reworded current text. The append-only record and original commit require a match restricted to the literal published value with its surrounding phrase and the eight reviewed paths. No credential was exposed.

Product v2 remains 194/194. Stable release v0.1.0 points to 9476696. Verify the new main CI separately. No tag or distribution changes.

Earlier entries are historical.

### 0.1.0 · Record the stable release, verified package checksums and public multiarch registry

[Stable v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) published on 25 December 2026. All [17 CI jobs](https://github.com/desalvo/packsphere/actions/runs/51802762004) passed on 94766961856119b4d36f8a7c1d6ba57052dc64f8. The annotated tag and latest GitHub release point to the verified commit.

Product v2 remains 194/194 across 65 objectives. The general suite passed 2,013 tests at 90.92% combined coverage. Dedicated jobs verified all 29 deferred cases. All 96 native phases passed.

All 22 assets were verified against the draft and the published checksum manifest. Release downloads preserve the audited r333 packages from run 51722131561. Use the distribution-specific DEB filenames. The newly rebuilt packages are identified separately in rebuild-qualification.json.

GHCR serves ghcr.io/desalvo/packsphere:0.1.0 for Linux amd64 and arm64. Anonymous pull verified. OCI index sha256:9d6a80320eca69a6c5e1adefb822ce8b887aab35b2f5ff0942a89b8a2440b187. The release also includes offline Docker archives.

The Debian 13 amd64 Proxmox template passed three unprivileged LXC boots on Ubuntu. Two clean instances generated different identities, credentials and TLS certificates. Private data survived a restart. Independent root filesystem inspection verified 0:0 mode 0755, clean secrets and the original application payload. The Debian slim image omits a duplicate documentation license and changelog. The full license is available at /opt/packsphere/LICENSE.

Earlier, unpublished jobs stopped on UID allocation, container init, an interpreter alias and an RPM laboratory signature check. The final job passed all upgrade paths with signature checks unchanged. The superseded template with UID 1001 at its root was never published.

See docs/validation/r333/release/published.json and packaging/proxmox/README.md. No live Proxmox deployment, provider transaction or fiscal transmission. Preserve the published artifacts and tag. Any subsequent revision requires its own authorization.

Earlier entries are historical.

### 0.1.0 · Enforce root ownership in the LXC archive and verify default OCI startup and registry access

[CI 11bf641](https://github.com/desalvo/packsphere/actions/runs/51802133326) · Unprivileged LXC passed all three boots, HTTPS, persistent retrieval and distinct credentials. Independent inspection found UID 1001 on the tar root. Supersede that unpublished candidate, ensure the root is 0:0 with mode 0755 and test the extracted permissions before ID translation.

Test the OCI default database path in the writable application volume on both architectures. Verify anonymous GHCR access separately after publication. Check the final tag and asset hashes.

Earlier entries are historical.

### 0.1.0 · Verify LXC with the packaged Python ABI and clean up only the lab ID range

[CI 0767529](https://github.com/desalvo/packsphere/actions/runs/51801920447) · The unprivileged container reached HTTPS readiness with all three PackSphere units active. The test then called a missing generic python3 alias. Use the packaged interpreter, retain the generated AppArmor profile used by Proxmox and exercise native /run setup. Remove only the two verified lab allocations during cleanup.

Re-run the release checks against the updated SHA. Publication remains gated by the full CI and the unprivileged lab.

Earlier entries are historical.

### 0.1.0 · Prepare the LXC runtime mount and report early init failures under AppArmor

[CI 470e3c7](https://github.com/desalvo/packsphere/actions/runs/51801467944) · The new subordinate range worked. The runner started systemd in its unprivileged user namespace, but init exited with 255 before readiness. Give the guest a fresh /run mount and a generated LXC profile, preserve console diagnostics and detect early exit.

Re-run the release checks against the updated SHA. Publication remains gated by the full CI and the unprivileged lab.

Earlier entries are historical.

### 0.1.0 · Allocate isolated subordinate IDs for the unprivileged Proxmox template test

[CI 6c65ecb](https://github.com/desalvo/packsphere/actions/runs/51801244619) · Both OCI platforms passed. LXC rejected the default UID mapping before boot. Reserve an unused range for the ephemeral root launcher, check for overlaps, and remove it after the trial. No publication.

Re-run the release checks against the updated SHA. Publication remains gated by the full CI and the unprivileged lab.

Earlier entries are historical.

### 0.1.0 · Build the Proxmox template and gate 0.1.0 distribution on verified packages and OCI images

The [four workflows on feb356e](https://github.com/desalvo/packsphere/commit/feb356ea3a6908362a1d23e7e63fadc341a5332a/checks) succeeded, including [13 main CI jobs](https://github.com/desalvo/packsphere/actions/runs/51726658592). The r333 archive passed independent offline verification.

The owner authorized main, CI, tag v0.1.0 and publication to GitHub and GHCR. No deployment or provider operations. Publish the exact five packages from run 51722131561 after matching their digests and application tree.

The new CI builds two OCI architectures and boots the Debian 13 template on unprivileged LXC before release. Verify CI, the public assets, annotated tag and registry digests before marking publication complete. No Proxmox cluster or physical host was modified.

Earlier entries are historical.

[Main CI](https://github.com/desalvo/packsphere/actions/runs/51724424968) passed 13/13 on a979e56 with 2,013 general tests and 90.92% combined coverage. The two optional Ruff previews failed their FatturaPA tests because the XSD setup only ran in the main workflow.

Product v2 remains 194/194 on source 2a69437. The qualified packages and the application tree are unchanged.

The [PDF job](https://github.com/desalvo/packsphere/actions/runs/51724425134) regenerated 12 manuals at d279396. Its old commit title mentioned r326. All 12 PDF texts match a979e56 and report r333. Workflow-only changes now verify manuals without writing them back. Future regeneration uses REVISION.

All three workflows now share the pinned XSD setup. Verify both previews, the PDF job and the main workflow on this push. No tag, package publication, deployment, payment or fiscal transmission.

Earlier entries are historical.

### r333 · Verify the first stable PackSphere 0.1.0 build and archive the package audits

All 13 CI jobs passed on [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). Independent replay matched the 27 input reports, final summary and all five package digests.

Product v2 reached 194/194 across 65 objectives. The accepted scope uses multi-node VM tests and offline commercial checks. Historical v1 remains 184.75/194 (95.2%).

2013 general tests passed at 90.92% combined coverage. All 29 deferred cases passed in dedicated jobs. Both VM pairs completed 2/2 jobs and rejected stale writers. All 96 native phases passed.

See [r333 evidence](validation/r333/RESULTS.md). The three native builds match Git. Their external Python dependencies passed pip-audit. The two high Bandit findings concern anonymous FTP. Prefer HTTPS or explicit FTPS.

This checkpoint pins the eight external Actions to verified Node 24 revisions. Recheck its CI on main. Keep the five original artifacts from the qualified SHA for the documented digests. No tag, published package, deploy, hardware operation, real provider transaction or fiscal transmission.

Earlier entries are historical.

### r333 · Prepare the first stable PackSphere 0.1.0 build without publication

The previous [r332 checkpoint](https://github.com/desalvo/packsphere/actions/runs/51707353193) passed. Verify the new push and its stable qualification artifact before selecting r333.

Product v2 was qualified on r332 at 194/194 points across 65 objectives. The same criteria apply to stable r333. Use only a passing qualification for the exact build. No publication or deployment is authorized.

Local Python 3.12 checks passed 2,013 tests across two runs with 29 deferred to integration. Combined statement and branch coverage was 90.92% using the full application denominator and no exclusions. Ruff reported zero diagnostics, the 12 manuals passed verification and pip-audit reported no known vulnerabilities in 39 third-party Python distributions in the local build.

Path indexing now covers mirror and S3 inventories. Streaming reduces backup and packaging memory. Fixed worker exit codes and duplicate account handling. Updated runtime dependencies and all 12 manuals. See [release notes](docs/RELEASE_0.1.0.md).

Archive the exact CI outputs with the independent audit before any future publication decision. No tag, published package, deploy, hardware, provider access or fiscal transmission.

Earlier entries are historical.

### r332 · Complete all 65 objectives under the approved product profile

All 13 jobs passed on [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). Independent replay matched the 24 reports, qualification summary and three original packages.

Product v2 reached 194/194 across 65 objectives. The owner accepted multi-node CI and virtual fencing for B16 and B18 and credential-free commercial preparation for B39 and B40. The historical v1 estimate remains 184.75/194 (95.2%).

1786 general tests passed at 78.67% coverage. All 29 deferred cases passed in dedicated jobs. Both VM pairs completed 2/2 jobs and rejected stale writers. All 80 native upgrade phases passed.

See [r332 evidence](docs/validation/r332/RESULTS.md). Use the archived candidate for the recorded digests. Recheck CI for subsequent commits. No release, tag, deployment, provider transaction, hardware operation or fiscal transmission.

Earlier entries are historical.

### r332 · Require multi-node VM fencing and credential-free commercial preparation

The previous [c0087f5 run](https://github.com/desalvo/packsphere/actions/runs/51674958972) passed 13/13. Check the new run before claiming r332 completion.

Historical v1 is 184.75/194 (95.2%). Product v2 retains all weights and changes B16, B18, B39 and B40 as requested. Award full points only on successful qualification.

Local checks passed for 72 tests, 12 manuals, release metadata and Ruff. One PostgreSQL test requires the dedicated CI job. The VM trials, XSD checks and all five upgrade paths require the new workflow.

See [scope](docs/PRODUCT_STATUS_R332.md). Archive qualified evidence after verifying CI. No hardware control, provider access, fiscal transmission, deployment, release or tag.

Earlier entries are historical.

## r331 · 24 December 2026

The [r331 qualification](validation/r331/RESULTS.md) passed on [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451). The release candidate covers 65 objectives within the documented server profile. Paid plans start disabled. S3 registry storage and Stripe test checkout are opt-in. XML export is offline. The original global estimate is 95.2%. Check the source commit and SHA-256 of each package before installation. See the [operations guide](OPERATIONS_R331_EN.md) and [scope](PRODUCT_STATUS_R331.md).

La [qualificazione della r331](validation/r331/RESULTS.md) è passata su [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451). I 65 obiettivi hanno verifiche nel profilo concordato, con HA virtuale, S3 opzionale, Stripe di prova e XML offline. Il servizio parte in modalità gratuita. Il modello storico globale raggiunge il 95,2%. Prima di installare, verificare commit e SHA-256 di ciascun pacchetto. Consultare la [guida operativa](OPERATIONS_R331_IT.md) e il [perimetro](PRODUCT_STATUS_R331.md).

184.75/194 original v1 points. S3 registry adds 5, test Stripe integration 0.75 and validated invoice XML 1.25. Remaining 7 physical HA, 0.75 provider and settlement, 1.50 fiscal review and issuance. All remain outside this authorized test profile. Earlier entries are historical.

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

# CURRENT GITHUB SOURCE AND UAHP CHECKPOINT — 2026-12-18

## GitHub source import and PDF metadata verification — 2026-12-18

**Authoritative GitHub main:** complete source import commit `e2d196f5fe6529ff8ef59311c486e6689dc9d814` (782/782 expected exact Git blobs); 12 complete original PDF manuals committed in `9baaa2cce1231df6c0828aaed8da298ee0da1b83`; regenerated version-correct r326 PDFs in `0a9ee230bb3e6a0ad7ef93c2b19dcbdedda28da3`, GitHub Actions workflow 50345448054 **SUCCESS**, `scripts/build_manuals.py --check` passed.

**Product weighted planning estimate 44.2% (85.82/194)** unchanged; this is NOT RC readiness. CI quality runs 50343976483 and 50345448101 failed at Ruff; release metadata check passed, tests/packages/Docker skipped. r325 local full suite 1539 passed historically. r326 local full attempt before manual regeneration hit stale PDF r325 metadata (171 tests passed before first failure); after regeneration the manual builder check passed but no complete r326 suite is certified. B08–B13 and PostgreSQL/S3/HA/DR live gates remain open.

**Do not follow archived 'source import pending' statements below**. Read GitHub `HANDOFF.md`, `.handoff/state.json`, `docs/DEVELOPMENT_SNAPSHOT.json` and current CI before making changes.

---

# Resume checkpoint r326 — 2026-12-18

**IMPORTANT:** r326 is a verified local candidate; as of this checkpoint `desalvo/packsphere` main still contains UAHP handoff only, not the application source. Never treat the GitHub checkpoint as a source baseline until the complete application is imported and validated. Preserve GitHub `AGENTS.md`, `HANDOFF.md` and `.handoff/` protocol files.

r325 full suite: 1539 passed, 1 warning; r326 release-gate regressions: 9 passed. Ruff unavailable, RC not ready, B08–B13 open. Estimated total completion 44.2% (85.82/194). Follow UAHP on GitHub; update the remote state at the actual import commit, not earlier. No force pushes/tags/releases/live deployments.

---

## CURRENT r325 — leggere prima dello storico

Prodotto stimato 44.2% (85.82/194), stesso modello ponderato v1.
Base r323 recuperata; r324 menzionata ma non disponibile, nessun merge dichiarato.
B11 servizio di osservazione oraria gestita verificato localmente; 42 test mirati
passati, più 4 test manuali; 12 PDF rigenerati, lint dei nuovi moduli verde. B08-B13 e RC restano aperti. Ruff globale
1767 segnalazioni, suite integrale e infrastrutture reali non ripetute.
Leggere snapshot/status/backlog/baseline e istruzioni STORAGE_METERING_SERVICE.
Conservare le regole e lo storico, nessuna operazione Git o su server reali.

## LATEST HANDOFF: r323 (2026-10-23)
Read `docs/DEVELOPMENT_SNAPSHOT.json` and `docs/DEVELOPMENT_STATUS.md` first. POSIX OCI nested-repository inventory now shared by quota enforcement and storage metering. 11 tests passed; no production/HA/DR or live database validation. Product estimate unchanged at 43.7% (84.82/194). B08–B13 and Ruff/CI remain open. Do not issue commit/tag/release without authorization.

## LATEST r322 — authoritative checkpoint

Read `docs/DEVELOPMENT_SNAPSHOT.json` and `docs/PRODUCT_COMPLETION_BASELINE_V1.json` first. B10 mirror GET/HEAD/Range metering implemented, but B08–B13 OPEN. Product estimate 43.7%; seven selected tests passed. No full suite, Ruff or live infrastructure tests. Software revision r322. No commit or deployment performed.

## LATEST r321 — read first

Software r321, product completion model v1 estimate 43.6% (84.67/194). B08–B13 OPEN; RC NOT READY. Current self-contained state: DEVELOPMENT_SNAPSHOT.json, DEVELOPMENT_STATUS.md, DEVELOPMENT_BACKLOG.json, DEVELOPMENT_INVENTORY.json, PRODUCT_COMPLETION_BASELINE_V1.json, validation/r321/targeted-tests.log. Follow release safety restrictions. Historical notes below are archival and may contain stale revision numbers.

## LATEST: r320 (read first)

Product 43.5% estimate (84.42/194), B08-B13 remain OPEN, RC NOT READY. Read DEVELOPMENT_SNAPSHOT.json, DEVELOPMENT_STATUS.md, DEVELOPMENT_BACKLOG.json, PRODUCT_COMPLETION_BASELINE_V1.json and validation/r320/targeted-tests.log. Follow all safety and commit rules. This package is self-contained; no chat history is required.

## r319 latest update

See DEVELOPMENT_STATUS.md and DEVELOPMENT_SNAPSHOT.json for verified 55-test result, B10 OCI ranges and B37 image tag fixes. B08–B10 remain open; no RC declared.

**Latest software: r318 (PRE-RC); product estimate 43.1% (83.62/194); B08–B13 OPEN. Read DEVELOPMENT_SNAPSHOT.json, DEVELOPMENT_BACKLOG.json and validation/r318 first. Never infer closure or RC qualification.**

**Latest software: r317 (PRE-RC); completion estimate 42.9%; read DEVELOPMENT_SNAPSHOT.json, DEVELOPMENT_STATUS.md and validation/r317. B08-B13 still OPEN.**

## HEAD CURRENT: r315 — leggere prima dello storico

Revision software r315. Prodotto 42.8% stimato (83.02/194, baseline v1). RC **NOT READY**. r315: B09 read-only-by-default OCI POSIX usage recovery (`packsphere-oci-metering-reconcile`, `--apply` esplicito), 10 test mirati passati. Non equivale a riconciliazione fisica generale. Ruff, full suite, PostgreSQL/S3 e collaudi DR/HA restano bloccanti. Vedere docs/DEVELOPMENT_STATUS.md e docs/validation/r315/targeted-tests.log.

## Stato corrente r314 (leggere prima delle indicazioni storiche)

Revisione r314. Avanzamento prodotto stimato 42.6% (82.72/194). 15 test r314 selettivi passati. B09 OCI metering ora copre monolitico e resumable, ma resta incompleto per il crash gap tra pubblicazione POSIX e registrazione contabile. Priorità: recupero e riconciliazione B09, B08/B10–B13, lint B35, collaudi infrastrutturali. Leggere snapshot JSON e log r314; non inferire full-suite.

# PackSphere: handoff indipendente dalla chat

Questo archivio cumulativo contiene il codice e l'intera memoria operativa necessaria a riprendere lo sviluppo senza accesso a conversazioni precedenti. **Il contenuto del package prevale su messaggi non verificati della chat.**

## Istruzioni automatiche alla prossima chat

1. Estrarre tutto l'archivio e leggere nell'ordine `docs/DEVELOPMENT_SNAPSHOT.json`, questo file, `docs/DEVELOPMENT_STATUS.md`, `docs/DEVELOPMENT_BACKLOG.json`, `docs/DEVELOPMENT_INVENTORY.json` e `docs/PRODUCT_COMPLETION_BASELINE_V1.json`.
2. Controllare `REVISION`, `packsphere/_build_revision.py`, test e log. Il software è r310. Conservare gli ID C01-C24, B01-B41 e lo storico cumulativo.
3. Riportare sempre **due barre**: avanzamento del prodotto stimato (42.2% al r310, modello v1) e avanzamento del ciclo. Ricalcolare con la formula e i pesi fissi presenti nel JSON, aggiornando evidenze e punteggi; mai usare numero dei task come denominatore.
4. Implementare più attività coerenti per ciclo, scrivere test di regressione, eseguire almeno suite mirate e distinguere suite integrale, CI, infrastruttura reale e simulazione. Non dichiarare chiuse DR/HA, PostgreSQL o S3 senza collaudi reali.
5. Aggiornare status, backlog, inventario, baseline, snapshot e log a ogni nuovo package. Incrementare la revisione **solo se cambia software**. Confezionare il cumulativo con SHA-256.
6. Il commit suggerito deve essere **una sola riga in inglese** e riepilogare tutte le modifiche dall'ultimo commit **esplicitamente dichiarato dall'utente**; se ignoto segnalare l'assunzione. Vietato eseguire commit, push, tag, release o agire su server veri senza autorizzazione.

## Stato e limiti

- r301: audit integrale storico, 1471 test passati, coverage 77,66%, Ruff 1700 segnalazioni. NON attribuire alla r310.
- r310: 21 test mirati superati, nessuna nuova full-suite. Nuovo audit `packsphere-usage-reconcile` read-only; non implica riconciliazione con dati fisici o fatturazione certificata.
- Livello globale stimato 42.2% = 81.81 / 194 punti (modello di pianificazione v1, non percentuale certificata).
- Priorità immediate B08–B13 e debito lint B35, poi audit/fencing e collaudi reali.

## File di recupero

- `docs/DEVELOPMENT_SNAPSHOT.json`: registro machine-readable corrente.
- `docs/DEVELOPMENT_STATUS.md`: aggiornamenti e storico r301-r310.
- `docs/PRODUCT_COMPLETION_BASELINE_V1.json`: pesi ed evidenze per la stima.
- `docs/DEVELOPMENT_BACKLOG.json`, `docs/DEVELOPMENT_INVENTORY.json`: Bxx/Cxx.
- `docs/DEVELOPMENT_AUDIT_R301_IT.md`: audit originale.
- `docs/validation/r310/targeted-tests.log`: test r310.

## Update r310

- Metering keys are limited to 143 characters to accommodate the `ledger:` prefix in a 150-character PostgreSQL outbox key field. Tenant IDs must be positive integers.
- Read-only reconciliation reports invalid ledger units/quantities and dead-letter usage outbox events; it does **not** reconcile physical storage against billing.
- Targeted regressions: see `docs/validation/r310/targeted-tests.log`. Full suite and PostgreSQL runtime remain unverified.

## Update r310

- Usage replay now refuses missing or mismatched ledger/outbox pairs, rather than silently accepting the duplicate key.
- Read-only reconciliation flags cross-tenant outbox ownership and impossible delivery state.
- Selected test log: `docs/validation/r310/targeted-tests.log`; **18 passed**, full-suite not run.

## Update r311

- Current executable revision **r311**. Product completion **42.2%** (81.87/194 weighted points).
- Hardening: manual dead-letter replay validates linked ledger/outbox; delivery checks known billing units and nonnegative quantities.
- 41 selected tests passed. Read `docs/validation/r311/INTERNAL_30_CHECKPOINTS.md` for the 30 recorded internal checkpoints. This is one engineering cycle, not 30 completed capabilities.
- Whole suite, Ruff, PostgreSQL/S3 and live DR/HA have **not** been validated for r311.

### Latest r312 handoff
Read `docs/DEVELOPMENT_SNAPSHOT.json`, `docs/DEVELOPMENT_STATUS.md`, `docs/DEVELOPMENT_BACKLOG.json`, `docs/PRODUCT_COMPLETION_BASELINE_V1.json`, and `docs/validation/r312/targeted-tests.log`. B08 is still partial. Estimated global progress 42.3% (82.07/194). Do not assume PostgreSQL cross-tenant concurrency is verified.

### Aggiornamento r313

Usare la revisione software **r313**, snapshot e backlog aggiornati. La baseline globale resta **42,3%** (82,07/194). Correzione del cleanup globale delle prenotazioni con advisory lock PostgreSQL ordinati, regressioni prenotazioni 6/6 verdi; concorrenza reale PostgreSQL non verificata. Le attività B08–B13 restano aperte. Non assumere nuovi commit dichiarati dall'utente. Vedere `docs/validation/r313/targeted-tests.log`.

### r316 update (2026-10-22)
Start from r316; `docs/DEVELOPMENT_SNAPSHOT.json` and `docs/validation/r316/RC_GATES_IT.md` take precedence over older historical statuses. 42.8% product estimate unchanged. OCI long-repository billing key fixed and tested; RC is blocked. See new tests and logs. Do not infer that the 23 selected tests represent a full suite. Keep one-line cumulative English commit message since last *declared* commit, and do not actually commit/push/tag/release without explicit permission.
