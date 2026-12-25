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

# PackSphere 0.1.0 r332 · RC

**Product v2 · 100% · 194/194.** All 13 jobs passed on [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Verified results and package checksums](validation/r332/RESULTS.md). Multi-node VM trials and offline commercial checks satisfy the agreed criteria. No production authorization.

**Prodotto v2 · 100% · 194/194.** Tutti i 13 job sono passati su [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Risultati e checksum](validation/r332/RESULTS.md). HA e fencing su VM, Stripe simulato ed esportazione XML offline soddisfano i criteri concordati. La messa in produzione resta separata.

Use [product profile v2](PRODUCT_STATUS_R332.md) and the existing r331 checks with one additional native baseline, r331. Require all five upgrade sources, the same three candidate hashes, two live CI guest pairs and the offline commercial checks. Read product_completion in the verified report. Production admission is independent.

La prova r332 include anche la r331 tra le cinque revisioni di partenza. La qualifica richiede 80 passaggi sui quattro client. Verificare che il rapporto del commit selezionato riporti 194/194 e che i digest dei pacchetti coincidano.

# PackSphere 0.1.0 r331 · Release candidate

Qualified r331 build · [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451) · [Reports](validation/r331/RESULTS.md)

Previous qualified r330 build · [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372) · [Verified reports and package checksums](validation/r330/RESULTS.md)

## Acceptance on main

Select the [workflow](https://github.com/desalvo/packsphere/actions/workflows/ci.yml) for the exact commit. Require **RC qualification** to finish successfully. A skipped job, a green run on a different commit or a channel value alone cannot qualify a build. Download `rc-qualification` and the three package archives from the same run. Compare the SHA-256 values in `qualification.json` with the extracted package files. The reports are retained for 30 days. Keep a copy with the candidate. Their checksums provide integrity within this trusted CI run. They are not publisher signatures.

| Requirement | Blocking check |
| --- | --- |
| [Product checks](PRODUCT_STATUS_R331.md) | Match every deferred case to a passing run on a dedicated runner. Require evidence for all 65 objectives. |
| Source and manuals | Secret scan including extracted PDF text, handoff ancestry, channel and package metadata, 12 bilingual manuals, clean Ruff, full suite and coverage |
| B08–B13 | PostgreSQL cross-tenant races, Garage retries after audit failure, ledger and outbox validation, real transfers and failed ASGI sends, interrupted settlement and publication replay |
| B14–B15 | Durable API and OCI intents, outcomes and reconciliation. The PostgreSQL test enumerates mutating routes under exclusive capture. Worker, cleanup and outbox tests verify blocked writes and release of locks. |
| B16–B18 | Two VM pairs on disposable runners. Lost primary, interrupted replication, partition, virtual fencing and exclusive takeover. Two cold restores with stopped writers on one runner, no lost acknowledged writes and at most 180 seconds per restore. |
| Distribution | All applicable OCI Distribution 1.1.1 cases with the six reviewed skips, authenticated image transfers, private credentials, signed APT and DNF repositories |
| Installation | Four baselines on each of four OS clients. Private writes and reads across Docker and Podman restarts and Kubernetes API pod replacement with PostgreSQL and a persistent volume. |
| Interface and commercial scope | Chromium workflows, bilingual console, permissions, signed sandbox events, simulated subscription, refund and non-fiscal documents |

Repository and OCI storage default to POSIX. The optional S3 registry requires a SQL catalog and a private checkout. Stripe is disabled by default and test-only. Both FatturaPA examples require XSD validation. Hardware fencing is optional for both RC and production HA. The lab uses a service port forward, so site ingress, DNS, storage service levels, real billing and fiscal approval remain separate. The [production checks](../packsphere/production_gates.py) are unchanged. No tag, release, upload to a package registry or production rollout occurs on main.

## Accettazione della candidata

Verificare il job **RC qualification** nella CI del commit scelto. Un esito omesso o riferito a un commit precedente lascia la candidata in valutazione. Conservare il pacchetto di prove `rc-qualification` e i tre archivi nativi della stessa esecuzione. Confrontare i digest SHA-256 contenuti in `qualification.json` con i file estratti. Le firme di prova valgono solo per il laboratorio.

- L'esecuzione ricontrolla sorgenti, segreti, manuali, copertura, browser, accessi e simulatore commerciale. PostgreSQL e Garage verificano il conteggio dopo errori di audit e tentativi ripetuti. Il blocco delle scritture comprende i download contabilizzati dagli snapshot.
- Per l'HA valgono perdita del primario, partizione e fencing su VM. Il test hardware è facoltativo anche per la produzione. I ripristini a scritture ferme richiedono zero perdite e un massimo di 180 secondi per passaggio nel laboratorio.
- Si verificano la matrice OCI, gli aggiornamenti da r327, r328, r329 e r330 sui quattro client nativi, il riavvio di Docker e Podman e la sostituzione del pod API con database PostgreSQL e volume persistente.
- Per il sito restano da configurare e validare TLS, DNS, Ingress e storage. S3 copre anche OCI e repository previa inizializzazione. POSIX rimane predefinito. Traffico misurato all'invio applicativo. Stripe è facoltativo e solo di prova. FatturaPA produce XML senza invio. La qualificazione non abilita operazioni reali.

[Upgrade EN](OPERATIONS_R331_EN.md) · [Aggiornamento IT](OPERATIONS_R331_IT.md) · [HA](../tests/lab/virtual/README.md) · [DR](SITE_RECOVERY.md) · [OCI](OCI_LIFECYCLE.md) · [APT and DNF](NATIVE_UPGRADES.md) · [Metering](METERING.md)
