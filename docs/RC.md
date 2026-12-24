# PackSphere 0.1.0 r330 · Release candidate

Qualified r330 build · [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372) · [Verified reports and package checksums](validation/r330/RESULTS.md)

## Acceptance on main

Select the [workflow](https://github.com/desalvo/packsphere/actions/workflows/ci.yml) for the exact commit. Require **RC qualification** to finish successfully. A skipped job, a green run on a different commit or a channel value alone cannot qualify a build. Download `rc-qualification` and the three package archives from the same run. Compare the SHA-256 values in `qualification.json` with the extracted package files. The reports are retained for 30 days. Keep a copy with the candidate. Their checksums provide integrity within this trusted CI run. They are not publisher signatures.

| Requirement | Blocking check |
| --- | --- |
| [Product checks](PRODUCT_STATUS_R330.md) | Match every deferred case to a passing run on a dedicated runner. Require evidence for all 65 objectives. |
| Source and manuals | Secret scan including extracted PDF text, handoff ancestry, channel and package metadata, 12 bilingual manuals, clean Ruff, full suite and coverage |
| B08–B13 | PostgreSQL cross-tenant races, Garage retries after audit failure, ledger and outbox validation, real transfers and failed ASGI sends, interrupted settlement and publication replay |
| B14–B15 | Durable API and OCI intents, outcomes and reconciliation. The PostgreSQL test enumerates mutating routes under exclusive capture. Worker, cleanup and outbox tests verify blocked writes and release of locks. |
| B16–B18 | Two VM pairs on disposable runners. Lost primary, interrupted replication, partition, virtual fencing and exclusive takeover. Two cold restores with stopped writers on one runner, no lost acknowledged writes and at most 180 seconds per restore. |
| Distribution | All applicable OCI Distribution 1.1.1 cases with the six reviewed skips, authenticated image transfers, private credentials, signed APT and DNF repositories |
| Installation | Three baselines on each of four OS clients. Private writes and reads across Docker and Podman restarts and Kubernetes API pod replacement with PostgreSQL and a persistent volume. |
| Interface and commercial scope | Chromium workflows, bilingual console, permissions, signed sandbox events, simulated subscription, refund and non-fiscal documents |

The server profile uses S3 for files and backups, POSIX for repositories and OCI, and application sends for traffic accounting. Hardware fencing is optional for both RC and production HA. The lab uses a service port forward, so site ingress, DNS, storage service levels, real billing and fiscal approval remain separate. The [production checks](../packsphere/production_gates.py) are unchanged. No tag, release, upload to a package registry or production rollout occurs on main.

## Accettazione della candidata

Verificare il job **RC qualification** nella CI del commit scelto. Un esito omesso o riferito a un commit precedente lascia la candidata in valutazione. Conservare il pacchetto di prove `rc-qualification` e i tre archivi nativi della stessa esecuzione. Confrontare i digest SHA-256 contenuti in `qualification.json` con i file estratti. Le firme di prova valgono solo per il laboratorio.

- L'esecuzione ricontrolla sorgenti, segreti, manuali, copertura, browser, accessi e simulatore commerciale. PostgreSQL e Garage verificano il conteggio dopo errori di audit e tentativi ripetuti. Il blocco delle scritture comprende i download contabilizzati dagli snapshot.
- Per l'HA valgono perdita del primario, partizione e fencing su VM. Il test hardware è facoltativo anche per la produzione. I ripristini a scritture ferme richiedono zero perdite e un massimo di 180 secondi per passaggio nel laboratorio.
- Si verificano la matrice OCI, gli aggiornamenti da r327, r328 e r329 sui quattro client nativi, il riavvio di Docker e Podman e la sostituzione del pod API con database PostgreSQL e volume persistente.
- Per il sito restano da configurare e validare TLS, DNS, Ingress e storage. S3 copre file e backup. OCI e repository usano POSIX. Traffico misurato all'invio applicativo. Abbonamenti e fatture sono simulati. La qualificazione non abilita operazioni reali.

[Upgrade EN](OPERATIONS_R330_EN.md) · [Aggiornamento IT](OPERATIONS_R330_IT.md) · [HA](../tests/lab/virtual/README.md) · [DR](SITE_RECOVERY.md) · [OCI](OCI_LIFECYCLE.md) · [APT and DNF](NATIVE_UPGRADES.md) · [Metering](METERING.md)
