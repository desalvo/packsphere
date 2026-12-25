# PackSphere 0.1.0 · Stable build r333

[Published release](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) · [Asset manifest](release/published.json) · [LXC test](release/lxc-test.json) · [SHA-256](release/SHA256SUMS)

The original qualification below describes the pre-publication tests and package paths. The final release adds the Proxmox template and both OCI architectures. The installer uses the release names.

**Product v2 · 100% · 194/194 points · 65/65 objectives.** All 13 CI jobs passed on [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). Independent replay matched the 27 input reports, final summary and all five package digests.

[Source](https://github.com/desalvo/packsphere/commit/2a694379ec56b40914c13f53d3b372e5bd9625e8) · [Qualification](qualification/qualification.json) · [Scope](../../PRODUCT_COMPLETION_V2.json) · [Release notes](../../RELEASE_0.1.0.md)

2013 general tests passed at 90.92% combined coverage. All 29 deferred cases passed in dedicated jobs. Both VM pairs completed 2/2 jobs and rejected stale writers. All 96 native phases passed. Counts across groups overlap.

| Check | Result |
| --- | --- |
| [Coverage](qualification/coverage.json) | 14940/16067 statements and 5167/6048 branches. CI requires at least 90% combined and treats Python deprecations as errors in the general suite. |
| [Crash](qualification/crash.json) and [fencing](qualification/fence.json) | Four distinct guest boots across two VM pairs. Manual promotion took 1.382 s after the crash and 1.374 s in the fencing trial. Before fencing the old primary still made progress and the guard refused promotion. The supervisor stopped the guest and verified exclusion. Both tests accelerated lease expiry. |
| [Database](qualification/cases-database.json), [storage](qualification/cases-storage.json) and [browser](qualification/cases-browser.json) | 49 database, 6 storage and 15 browser cases passed. |
| [Recovery](qualification/site-recovery.json) | Two cold restores on one host with writers stopped. Recovered 2/2 and 4/4 acknowledged objects in 2.8669 and 2.3891 s. |
| [Distribution](qualification/conformance.json) and [clients](qualification/oci-clients.json) | 73 applicable cases passed, six conditional skips. Docker, Podman and Apptainer passed. [Restart checks](qualification/runtime.json) include Kubernetes persistence. |
| [Native upgrades](../../NATIVE_UPGRADES.md) | Six baselines from r327 to r332 on Ubuntu 24.04, Debian 13 and Rocky Linux 9 and 10. Each path includes install, upgrade, rollback and re-upgrade with disposable lab signatures. |
| [Commercial preparation](qualification/cases-quality.json) | Free default, administrator switch, simulated Stripe responses, retry and reconciliation. FPA12 and FPR12 drafts validated offline with XSD 1.2.3. |

## Review of packaged Python dependencies

The [native audit](audit/summary.json) compares installed application files with Git, inventories distribution metadata and hashes bundled license files. The [tool versions and static findings](audit/static.json) accompany the results. Each distinct set of external Python pins was checked with pip-audit in strict mode on 25 December 2026. Operating system packages and container base images are outside this review.

| Package | Matching application files | External Python distributions | License and notice files | Known vulnerabilities |
| --- | ---: | ---: | ---: | ---: |
| [packsphere-deb](audit/packsphere-deb/inventory.json) | 118 | 39 | 71 | [0](audit/packsphere-deb/audit.json) |
| [packsphere-debian13](audit/packsphere-debian13/inventory.json) | 118 | 39 | 71 | [0](audit/packsphere-debian13/audit.json) |
| [packsphere-rpm](audit/packsphere-rpm/inventory.json) | 118 | 39 | 71 | [0](audit/packsphere-rpm/audit.json) |

Keep the third-party notices and corresponding source for LGPL dependencies available before redistribution. Bandit reported two high findings for anonymous plaintext FTP in mirror.py and 21 low findings. Use HTTPS or explicit FTPS. No production authorization or signing for public distribution is implied.

## Local measurements

[Three samples per build](performance.json) compare r332 and r333 using Python 3.12. Median collision checks for 6,000 distinct paths fell from 3.870 s to 4.35 ms. Paths followed `repos/{i%20}/dist/{i%90}/pkg-{i}.deb`. For a 64 MiB backup sent to two simulated peers, median peak Python allocations fell from 67114522 to 270175 bytes. These measurements exclude real network throughput and process RSS.

## Risultati e limiti

Tutti i 13 job sono riusciti. La verifica indipendente ha riprodotto i 28 file della qualifica e controllato le impronte dei cinque pacchetti. Nella suite generale sono passati 2.013 test con una copertura combinata del 90,92%. I 29 casi rinviati sono passati nelle prove dedicate. Sono riuscite le 96 fasi di installazione, aggiornamento, ritorno alla revisione precedente e nuovo aggiornamento.

Le due coppie di VM hanno conservato entrambi i lavori senza duplicati. La promozione è manuale e le prove usano una scadenza accelerata del lease. Il profilo concordato esclude lo spegnimento fisico. Il servizio parte gratuito, Stripe è simulato e FatturaPA genera XML in locale senza emissione o trasmissione.

Su 6.000 percorsi il controllo locale passa da circa 3,87 secondi a 4,35 millisecondi. Con due destinatari simulati e un backup da 64 MiB il picco di allocazioni Python passa da circa 64 MiB a 264 KiB. Sono mediane di tre prove locali. La tabella riporta i risultati dell’audit delle dipendenze Python incluse in ciascun pacchetto nativo. Il controllo esclude il sistema operativo e le immagini di base. Conservare gli avvisi di licenza e i sorgenti corrispondenti dei componenti LGPL. I due rilievi alti di Bandit riguardano FTP anonimo in chiaro. Preferire HTTPS o FTPS esplicito.

La preparazione termina con la verifica dei pacchetti. Restano esclusi tag, pubblicazione e deploy.

## Offline verification

Use artifacts from run 51722131561 in folders named after each artifact under EVIDENCE. Set GITHUB_SHA to 2a694379ec56b40914c13f53d3b372e5bd9625e8 and GITHUB_RUN_ID to 51722131561. Run `python3 -I -B -O scripts/qualify_rc.py "$EVIDENCE" NEW_OUTPUT` from the tested checkout and compare the results with qualification. Offline replay verifies recorded evidence. HA and recovery reports expire after 30 days. Repeat CI for fresh evidence. Check each extracted native site-packages directory with scripts/runtime_inventory.py and scan the resulting runtime.txt with `pip-audit --strict --disable-pip --no-deps -r runtime.txt` to refresh the dependency review.

## Package SHA-256

- `packsphere-deb/packsphere_0.1.0-333_amd64.deb` · `569c51b778a907e87da0f58b0f890d404b9507b2b4ce5321dab99d83b879a647`
- `packsphere-debian13/packsphere-debian13.deb` · `3feb0e2890cedd308a33e71613b7e4eb61051a4cf4c1f22fe3f3b79611c3d539`
- `packsphere-rpm/packsphere-0.1.0-333.x86_64.rpm` · `9ceda4932a94af7001838690264a74995c6da910d6ea07e05b29a879481b8e76`
- `packsphere-python/packsphere-0.1.0-py3-none-any.whl` · `c0c641a76d97f11f20ca38ce6fa3c09145c5f2ddd98ed3074c17ec8646941a44`
- `packsphere-python/packsphere-0.1.0.tar.gz` · `5b6aa75be21886594e5729f775a9cab889466854723f174782ecc7c0d42d3da6`
