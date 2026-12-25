# PackSphere 0.1.0 · Build stabile r333

## Prima versione stabile · 25 dicembre 2026

[Scarica v0.1.0](https://github.com/desalvo/packsphere/releases/tag/v0.1.0) · [Impronte](docs/validation/r333/release/SHA256SUMS) · [Guida Proxmox](packaging/proxmox/README.md) · [File verificati](docs/validation/r333/release/published.json)

Per Linux amd64 e arm64 eseguire `docker pull ghcr.io/desalvo/packsphere:0.1.0`. Per Proxmox VE usare il template CT Debian 13 amd64. Ubuntu 24.04 e Debian 13 richiedono DEB distinti. Un solo RPM supporta Rocky Linux 9 e 10 con Python 3.12. Tutti i [17 job della release](https://github.com/desalvo/packsphere/actions/runs/51802762004) sono riusciti sul commit del tag.

**Build stabile · 100% · 194/194.** Tutti i 13 job sono passati su [2a69437](https://github.com/desalvo/packsphere/actions/runs/51722131561). [Risultati, audit e impronte dei pacchetti](docs/validation/r333/RESULTS.md). Consultare la pagina della release per lo stato della distribuzione.

Consultare le [note della versione](docs/RELEASE_0.1.0.md) e i [manuali](docs/MANUALS.md). Il deploy rimane separato. Il rapporto della CI verifica i 65 obiettivi, la copertura, il failover e il fencing in VM e le impronte dei pacchetti. Restano invariati l’avvio gratuito, le prove Stripe simulate e la generazione XML in locale.

## Cronologia

# PackSphere 0.1.0-r332 · RC

**Prodotto v2 · 100% · 194/194.** Tutti i 13 job sono passati su [18e013c](https://github.com/desalvo/packsphere/actions/runs/51705330518). [Risultati e checksum](docs/validation/r332/RESULTS.md). HA e fencing su VM, Stripe simulato ed esportazione XML offline soddisfano i criteri concordati. La messa in produzione resta separata.

Il [profilo di prodotto v2](docs/PRODUCT_COMPLETION_V2.json) mantiene 65 obiettivi e 194 punti. La qualifica richiede HA e fencing su più VM, servizio gratuito per impostazione predefinita, prove Stripe simulate senza account e verifica XML dei due profili FatturaPA. Controllare la CI e il relativo qualification.json prima di scegliere il pacchetto. [Guida operativa](docs/OPERATIONS_R332_IT.md) · [Criteri](docs/PRODUCT_STATUS_R332.md)

# PackSphere 0.1.0-r331 · RC

La [qualificazione della r331](docs/validation/r331/RESULTS.md) è passata su [9fca6b8](https://github.com/desalvo/packsphere/actions/runs/51667405451). I 65 obiettivi hanno verifiche nel profilo concordato, con HA virtuale, S3 opzionale, Stripe di prova e XML offline. Il servizio parte in modalità gratuita. Il modello storico globale raggiunge il 95,2%. Prima di installare, verificare commit e SHA-256 di ciascun pacchetto. Consultare la [guida operativa](docs/OPERATIONS_R331_IT.md) e il [perimetro](docs/PRODUCT_STATUS_R331.md).

Il servizio resta gratuito per impostazione predefinita. Il pagamento Stripe di prova, l’esportazione XML FatturaPA e i repository APT, RPM e OCI su S3 richiedono un’azione esplicita. [Guida operativa](docs/OPERATIONS_R331_IT.md) · [Perimetro](docs/PRODUCT_STATUS_R331.md) · [Manuali](docs/MANUALS.md). Verificare la qualificazione del commit scelto. Le sezioni precedenti descrivono le rispettive revisioni.

## PackSphere 0.1.0-r330 · RC

La [qualificazione della r330](docs/validation/r330/RESULTS.md) è passata su [5fb3003](https://github.com/desalvo/packsphere/actions/runs/51654179372). I 65 obiettivi hanno verifiche nel profilo concordato, con HA virtuale, storage ibrido e simulatore commerciale. Il modello storico globale raggiunge il 91,6%. Prima di installare, verificare commit e SHA-256 di ciascun pacchetto. Consultare la [guida operativa](docs/OPERATIONS_R330_IT.md) e il [perimetro](docs/PRODUCT_STATUS_R330.md).

## PackSphere 0.1.0-r329 · 24 dicembre 2026

I 13 job di [GitHub Actions](https://github.com/desalvo/packsphere/actions/runs/51614273500) sono passati sul commit [ca95f7c](https://github.com/desalvo/packsphere/commit/ca95f7cc7ad4953504be4ed05dd1c929f13482d0). La verifica indipendente ha riprodotto i 12 rapporti e confermato i digest dei tre pacchetti. Le firme APT e DNF valgono per il laboratorio. Nessuna pubblicazione o attivazione in produzione. [Rapporto RC](docs/validation/r329/RESULTS.md)

Il canale rc richiede il superamento della [qualificazione](docs/RC.md) sul commit scelto. Controllare il risultato della CI e i digest dei pacchetti prima dell’installazione. Restano validi il laboratorio HA virtuale e le integrazioni commerciali in sandbox. Consultare le [istruzioni di aggiornamento](docs/OPERATIONS_R329_IT.md).

## PackSphere 0.1.0-r328 · 24 dicembre 2026

Il canale early comprende gestione di utenti e credenziali, sostituzione e cestino, registro OCI, replica autenticata in streaming, SFTP e WebDAV in lettura, coda condivisa, audit, monitoraggio e console bilingue. Il simulatore commerciale usa importi fittizi e documenti NON_FISCAL. Non prevede incassi né invii fiscali.

Consultare le [istruzioni di aggiornamento](docs/OPERATIONS_R328_IT.md), la [guida della console](docs/UI_FEATURES_IT.md), il [contratto della sandbox](docs/COMMERCIAL_SANDBOX.md), i [manuali](docs/MANUALS.md) e le [prove](docs/validation/r328/RESULTS.md). Dalla r327 arrestare i writer, verificare il backup e controllare il piano con `python scripts/migrate_postgres.py`. Aggiungere `--apply` per le migrazioni 0014–0016. Verificare che il piano risulti vuoto prima del riavvio. I file e i backup supportano S3. OCI e repository usano POSIX.

Il [collaudo HA virtuale](tests/lab/virtual/README.md) soddisfa i requisiti HA per RC e produzione. Le prove su host fisici e lo spegnimento hardware sono facoltativi. Per le prove isolate in CI consultare [ripristino di sito](docs/SITE_RECOVERY.md), [verifiche OCI](docs/OCI_LIFECYCLE.md) e [aggiornamenti nativi](docs/NATIVE_UPGRADES.md). [Le tre prove sono riuscite sul commit `049eb45`](docs/validation/r328/RESULTS.md). Seguono le revisioni precedenti.

## Primo avvio con Docker

Per una nuova installazione, dalla radice del repository, generare le credenziali locali con Python 3. Lo script crea `.env` con permessi 0600 senza stampare i segreti né sovrascrivere file esistenti.

```bash
python3 scripts/init_compose_env.py &&
docker compose config --quiet &&
docker compose up --build -d
```

Per un aggiornamento conservare il volume e la configurazione esistenti. Se si usavano i vecchi valori di esempio, seguire le [istruzioni di rotazione](README_IT.md#avvio-docker). Modificare `.env` da solo non cambia le password già salvate nel database.

## PackSphere 0.1.0-r327 · 24 dicembre 2026

Canale early. Per aggiornare dalla r326 fermare le scritture e verificare il backup PostgreSQL. Impostare PACKSPHERE_DATABASE_URL e usare `python scripts/migrate_postgres.py` per ispezionare il piano. L'opzione `--apply` applica le migrazioni 0011–0013 nella stessa transazione. Prima del riavvio controllare che il piano sia vuoto.

Consultare le [istruzioni operative](docs/OPERATIONS_R327_IT.md), le [regole delle quote](docs/QUOTA_ACCOUNTING_IT.md), la [contabilizzazione](docs/METERING.md), i [manuali](docs/MANUALS.md) e i [risultati](docs/validation/r327/RESULTS.md). Il calcolo integrato delle ore di occupazione richiede attivazione esplicita. Per FTP con credenziali usare FTPS o HTTPS. Per /readyz su S3 autorizzare HeadBucket.

Le verifiche di ripristino e promozione della replica sono state eseguite su un host. Il collaudo distribuito e la qualificazione RC restano aperti. Le sezioni seguenti riportano la cronologia.

## r263 — DR regression alignment

Strict activation retains fail-closed independent-input preflight. Updated four legacy evidence tests to supply required HMAC key and added explicit no-I/O regression for missing authentication. Audit/DR global certification remains open.


#### Registro ricevute per tenant (r226)
`GET /api/tenants/{slug}/billing/receipts/ledger?limit=100` restituisce una pagina di evidenze amministrative non fiscali con digest SHA-256. Riutilizzare `through_id` nelle pagine successive e avanzare `after_id` tramite `next_after_id`. Verifica offline: `packsphere.billing_receipt_ledger.verify_page(document)`. Non è una prova bancaria di pagamento né una firma digitale.


### r227 — Limite temporale lease e finalizzazione heartbeat
I lease scaduti esattamente al termine sono recuperabili; i worker arrestano il rinnovo prima della finalizzazione e non dichiarano successo se il thread non termina.

### r228 — Arresto controllato worker e conferma della pubblicazione
Il worker gestisce SIGTERM/SIGINT senza prendere ulteriori job e completa quello in corso. Prima di pubblicare mirror e repliche OCI ricontrolla il lease PostgreSQL. I report riportano `completed` solo dopo la conferma dello stato terminale del job. Una perdita del lease lascia un risultato incerto, da riconciliare: non costituisce fencing fisico dello storage distribuito.

PackSphere r234: export and verify tenant-scoped audit evidence offline with `python -m packsphere.audit_cli evidence FILE --tenant ID --hmac-key-file KEY` and `verify-evidence FILE --hmac-key-file KEY --require-authentication`. This is an administrative audit evidence feature, not a certification of complete transactional coverage.

### r244 — Immutable non-fiscal draft lifecycle

The tenant-scoped draft list now supports `after_id`, `through_id` and `limit` (1–500), providing stable, bounded cursor pagination. `GET /api/tenants/{slug}/billing/drafts/{draft_id}` retrieves one stored immutable preview and returns 404 if absent or from another tenant. Both routes verify stored document integrity on read. Previews remain non-payable and non-fiscal. No changes to existing stored records or schema are required.

### r245 — PostgreSQL recovery content evidence
Read-only REPEATABLE READ logical row digests on four core tables, signed reference HMAC, offline destination comparison, strict allowlist and fail-closed mismatch handling. This does not perform or certify atomic POSIX/S3 recovery; a quiesced source and real PostgreSQL validation remain required.

### r246 — Complete PostgreSQL logical recovery evidence
The PostgreSQL DR evidence CLI supports `capture --all-tables` for all public application tables with authenticated full-inventory comparison and automatic rejection of missing/extra tables. Previous four-table v1 evidence remains supported. Source capture requires writer quiescence; neither POSIX/S3 consistency nor external failover is certified.
