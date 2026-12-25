# PackSphere 0.1.0 r332 · Product qualification

**100% · 194/194 points · 65/65 objectives.** All 13 jobs passed on [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). Independent replay matched the 24 reports, qualification summary and three original packages.

[Source](https://github.com/desalvo/packsphere/commit/18e013cbf183c142a350c0155ef072e5a891cf8c) · [Qualification](qualification/qualification.json) · [Criteria](../../PRODUCT_COMPLETION_V2.json) · [Test matrix](../../PRODUCT_ACCEPTANCE.json)

1786 general tests passed at 78.67% coverage. All 29 deferred cases passed in dedicated jobs. Both VM pairs completed 2/2 jobs and rejected stale writers. All 80 native upgrade phases passed. Counts across groups overlap.

| Check | Evidence |
| --- | --- |
| [B16 · Fencing](qualification/fence.json) | A two-way network partition kept the old writer active. The guard refused early promotion. The supervisor stopped the primary guest and confirmed a closed SQL port, disk exclusion and a stationary counter before takeover. Manual promotion took 1.38 s. |
| [B18 · Multi-node HA](qualification/crash.json) | A second VM pair lost its primary. Manual promotion took 1.533 s. Both trials preserved two jobs, refused duplicate completion and rejected the previous lease for renewal, completion and publication. Four distinct guest boots. |
| [B39 · Stripe preparation](qualification/cases-database.json) | Free default, administrator switch, persistent disabled state, stable request identity across a simulated timeout and restart, signed events, duplicate detection and reconciliation. SQLite and PostgreSQL. All remote responses were simulated without a provider account. |
| [B40 · FatturaPA preparation](qualification/cases-quality.json) | Reviewed FPA12 and FPR12 drafts passed XSD 1.2.3 validation. Invalid input, stale reviews and void drafts were refused. XML download only. |
| [Storage](qualification/cases-storage.json) and [database](qualification/cases-database.json) | 6 dedicated storage cases and 49 database cases. |
| [Console](qualification/cases-browser.json) | 15 browser and mount checks including bilingual administration. |
| [Recovery](qualification/site-recovery.json) | Two cold restores with writers stopped. Recovered 2/2 and 4/4 acknowledged objects in 2.4476 and 2.5736 s. |
| [Distribution](qualification/conformance.json) | 73 applicable cases passed. Six conditional skips. The signed upgrade matrix covers r327 through r331 on Ubuntu 24.04, Debian 13 and Rocky Linux 9 and 10. |
| [Runtime](qualification/runtime.json) | Docker, Podman and Kubernetes persistence passed. |

## Interpretation

Product v2 reached 194/194 across 65 objectives. The owner accepted multi-node CI and virtual fencing for B16 and B18 and credential-free commercial preparation for B39 and B40. The historical v1 estimate remains 184.75/194 (95.2%). The 9.25 point difference follows from the approved change in acceptance criteria. The guest pairs ran on disposable runners. Promotion was manual, and the lab accelerated lease expiry. No physical power controller, live provider, settlement, fiscal issuance or transmission was tested. Production admission remains separate.

## Esito e limiti

Il perimetro concordato il 25 dicembre 2026 è completo. La matrice conserva pesi e obiettivi. I 9,25 punti di differenza derivano dai criteri accettati per HA, fencing e predisposizione commerciale. Nessuna prova fisica o operazione fiscale. Le due coppie di VM hanno recuperato entrambi i lavori senza duplicati. I tempi riguardano la promozione manuale in laboratorio, con scadenza del lease accelerata.

Il servizio parte in modalità gratuita. Per il collaudo non occorrono credenziali Stripe. I piani a pagamento restano disattivati fino alla scelta di un amministratore. Il flusso FatturaPA si conclude con il download XML. Le decisioni di pubblicazione e messa in produzione sono separate.

## Reproduction

Use the original artifacts from run 51705330518 in folders named after each artifact under EVIDENCE. From the tested checkout set GITHUB_SHA to 18e013cbf183c142a350c0155ef072e5a891cf8c and GITHUB_RUN_ID to 51705330518. Run `python3 -O scripts/qualify_rc.py "$EVIDENCE" NEW_OUTPUT` with a fresh destination. Compare all files with this qualification directory. The offline replay verifies saved evidence. Running the experiments again requires the CI laboratory. The SHA-256 values below are integrity checks for this run. HA and recovery evidence expires after 30 days. Re-run CI to renew it.

## Package SHA-256

- `packsphere-deb/packsphere_0.1.0-332_amd64.deb` · `e790a7d938ba8c6a4dc5f38bfbed1302f9956144ca4e264c4298c0a86ebaf7d2`
- `packsphere-debian13/packsphere-debian13.deb` · `70d1a38910b8320784e35f74e8e64cdf5ada654d25c4859988a944c13cc8b090`
- `packsphere-rpm/packsphere-0.1.0-332.x86_64.rpm` · `7d0de319b475b43da373e06e896d6450a843d8238bbc22d81acb21fb4d0916c8`
