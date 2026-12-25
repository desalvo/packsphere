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

## PackSphere 0.1.0-r327 · 24 dicembre 2026

Canale early. Per aggiornare dalla r326 fermare le scritture e verificare il backup PostgreSQL. Impostare PACKSPHERE_DATABASE_URL e usare `python scripts/migrate_postgres.py` per ispezionare il piano. L'opzione `--apply` applica le migrazioni 0011–0013 nella stessa transazione. Prima del riavvio controllare che il piano sia vuoto.

Consultare le [istruzioni operative](docs/OPERATIONS_R327_IT.md), le [regole delle quote](docs/QUOTA_ACCOUNTING_IT.md), la [contabilizzazione](docs/METERING.md), i [manuali](docs/MANUALS.md) e i [risultati](docs/validation/r327/RESULTS.md). Il calcolo integrato delle ore di occupazione richiede attivazione esplicita. Per FTP con credenziali usare FTPS o HTTPS. Per /readyz su S3 autorizzare HeadBucket.

Le verifiche di ripristino e promozione della replica sono state eseguite su un host. Il collaudo distribuito e la qualificazione RC restano aperti. Le sezioni seguenti riportano la cronologia.

## 0.1.0-r302 (2026-10-22)

CI read-only write protection; Compose mirror service fix; container toolchain and DEB/RPM payload adjustments; wheel metadata; OCI runtime upload caps; unlimited tenant quota persistence. Focused tests passed. Image installation, full suite, Ruff and real HA/DR tests still pending.

## 0.1.0-r253 — Offline verification workflows

- OCI layout verifier: `python -m packsphere.oci_layout_verify /layouts --batch --max-layouts 100` verifies bounded direct child layouts and emits a per-layout JSON report (nonzero exit on failure).
- Receipt ledger: `python -m packsphere.receipt_ledger_verify_cli page-1.json page-2.json` verifies independently stored ledger pages, their continuity, watermark, tenant, digest and currency totals (does not certify bank payments).
- No deployment changes, migrations, or changes to running servers are required by these CLI additions.

## 0.1.0-r253 — OCI import credentials and receipt ledger integrity

Pinned OCI import credential reads reject hardlinks, invalid UTF-8 and concurrent modifications; administrative receipt verification rejects non-integer tenant identifiers even with regenerated digests. Regression tests added; no external provider, HA or disaster-recovery certification.


PackSphere 0.1.0-r241: production evidence admission file safety: pinned regular inode, hardlink/symlink rejection, mutation checks and strict JSON decoding.
## r241 — Independent PostgreSQL recovery readiness

Recovery readiness supports `--postgres-url`, `--expected-postgres-database` and `--require-live-postgres`. A read-only live check validates destination database identity, writable-primary status and core PackSphere schema tables; the gate rejects failures. This **does not prove restored row-level identity**, full transactional snapshot consistency, physical fencing, or atomic cross-storage cutover. Use only in isolated staging with writer quiescence.

### r224 — Secure OCI replica configuration loading
Replica job execution and periodic scheduling now share bounded (64 KiB), no-follow reads of replica definitions using pinned directory/file descriptors. Reject symlinks, hardlinks, non-private permissions, oversized files, and concurrent replacement/modification. Regression tests cover adversarial configuration files. This does not certify HA or multinode failover.


## r213 — authenticated administrative closeout
Optional HMAC-SHA256 authentication of non-fiscal billing closeouts; offline verification supports `--hmac-key-file` and `--require-authentication`. Key files must be private (mode 0600). This proves shared-key possession, not bank settlement or fiscal issuance.

**r207:** Il ripristino controlla nuovamente l’identità del lock locale al termine delle operazioni prima di dichiarare successo. Non sostituisce il fencing distribuito.

**r206:** Il ripristino, la verifica non distruttiva e il preflight S3 supportano `--hmac-key-file CHIAVE` e `--require-authentication`. La verifica HMAC avviene prima di ogni modifica locale o remota; la chiave deve essere protetta (0600). Rimane necessario il fencing dei writer distribuiti.

**r205:** Verifica non distruttiva dello staging: `python -m packsphere.recovery_run ATTESTATION BUNDLE S3_EXPORT DESTINATION --verify-only` (opzionale `--verify-remote --bucket BUCKET`). Non attiva servizi né certifica la coerenza distribuita.

**r204:** La cattura coordinata verifica l’identità della directory di destinazione prima della finalizzazione e del lock prima del rilascio. Non sostituisce il fencing distribuito.

**r203:** La cattura coordinata rifiuta lock con hardlink o sostituiti e non finalizza la cattura se il marker di completamento viene sostituito. Rimane necessario un fencing distribuito esterno.



**r195:** Inventario backup firmato e verifica completa autenticata. Il DR distribuito resta da certificare.
r192: make PostgreSQL advisory-lock acquisition fail safe. A failed backend identification releases the acquired lock before returning the connection to its pool; if cleanup fails the connection is invalidated. Regression tests cover both branches. Physical storage fencing and real clustered validation remain open.

### r189 — Coerenza dei tempi dei lease multinodo

Con PostgreSQL, l’orologio del database (`clock_timestamp()`) è l’autorità condivisa per assegnazione, rinnovo, completamento e recupero dei job scaduti. SQLite resta disponibile per sviluppo e test. Il cambiamento riduce i problemi di disallineamento tra nodi, ma **non** sostituisce fencing fisico e collaudi su cluster.

## Recupero lease HA (r188)
I job scaduti rimessi in coda azzerano i timestamp del tentativo precedente. L’esaurimento definitivo dei tentativi registra l’ora di conclusione. Failover multinodo e fencing dello storage richiedono collaudi d’integrazione.


## r184: Three operational workflows
1. Fleet-wide mirror audit is fail-closed and JSON-safe on invalid paths/limits (exit 3), without a partial report.
2. The database backup inventory supports `--hash-files` to produce SHA-256 entries with inode/mutation checks. This is a static catalog of locally readable files, not a transactional snapshot.
3. `backup_integrity ARCHIVE --catalog CATALOG.json` binds a backup to the catalog's recorded filename, size and hash, rejecting missing/duplicate entries and unsafe catalog files. Catalogs need external integrity protection; they are not signed.
Neither distributed fencing nor coordinated online DR nor multinode HA is certified.

## r181 — OCI remoto
Il download dei blob avviene a blocchi verso lo staging con verifica SHA-256 e pubblicazione atomica senza sovrascrittura. Sono ancora necessari test con registry reali.

### r180 — integrità import OCI
L’importazione OCI offline verifica e vincola i byte effettivamente inviati, rifiuta blob oltre 128 MiB e token non sicuri e segnala le risposte remote non valide. Usare `python -m packsphere.oci_mirror_import --help`. Non sostituisce il fencing fisico.

Verifica dei trust store di firma: `python -m packsphere.trust_check --format all` (vedere `docs/TRUST_CHECK_R179_IT.md`).

Pianificazione offline rotazione firmatari: `python -m packsphere.signer_rotation prepare --current IMPRONTA --replacement IMPRONTA --output piano.json`; usare `verify` e `stage --name overlap|retired`. Nessuna chiave privata viene memorizzata e la distribuzione effettiva resta a carico degli operatori.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.


## 0.1.0-r172 — Mirror job diagnostics lifecycle (application-level complete)

- `python -m packsphere.mirror_job_reports --root STORAGE list|show|prune` exposes bounded diagnostic inspection and operator-confirmed retention cleanup.
- Read-only operations do not create storage directories. Report reads reject symlinks, nonregular and oversized objects, and detect inode replacement or mutation.
- `prune` previews by default, and `--confirm` explicitly enables removal of eligible stale reports; no active job is stopped or altered.
- This closes the local mirror **diagnostic-report operations** workflow, not distributed locking, artifact publication, or production HA certification.

## PackSphere 0.1.0-r170

r170: il restore del bundle offline prepara tutti i file e pubblica la destinazione in modo atomico su Linux, senza sovrascrivere directory concorrenti. Richiede renameat2 e fsync finale.


### r168 — Audit atomico bozze e revisione
Billing draft creation and review transitions persist audit records in the same SQL transaction; audit failure rolls back the business mutation, while idempotent replay does not create new audit records. This does not cover all administrative operations or fiscal billing.


## 0.1.0-r162 — POSIX artifact reconciliation (functional scope complete)

Read-only POSIX artifact reconciliation checks tenant isolation, missing and orphan objects, content digests and sizes, unexpected entries, bounded scans and CLI failure status. Uses pinned tenant-directory and object file descriptors, refuses symbolic links/special objects, and detects replacement or mutation while inspecting. Never deletes or repairs artifacts. This closes the local POSIX **reconciliation/diagnostics** workflow at the software level; it does not certify distributed fencing, repair, production storage or database transactions.


## 0.1.0-r160 — Chiusura amministrativa del billing

Introdotti `closeout` e `verify_closeout`: estrazione completa del portafoglio per tenant con watermark, paginazione, digest SHA-256 e verifica. Non equivale a fatturazione fiscale né conferma incassi. Per una vista atomica delle pagine è richiesto isolamento snapshot del database.

r158: I worker mirror/OCI verificano la continuità della sessione PostgreSQL con advisory lock; la perdita di heartbeat impedisce il completamento con successo. Non è fencing fisico su CephFS/NFS.

r142: ogni pacchetto RPM viene verificato singolarmente.

Riconciliazione billing r130: vedere `docs/BILLING_SETTLEMENT_R130_IT.md`; il prospetto non è fiscale e non attesta incassi bancari.

PackSphere 0.1.0-r129: registrazione manuale evidenze di incasso esterno con idempotenza e verifica di integrità; timeout CI 50 minuti. Non fiscale, nessun pagamento elaborato.

## 0.1.0-r127 — Audit amministrativo e esportazione deterministica billing
See docs/BILLING_AUDIT_R127_EN.md and docs/BILLING_AUDIT_R127_IT.md. Non-fiscal only; payments remain unsupported.

## 0.1.0-r123 — Bozze amministrative non fiscali persistenti
Snapshot con idempotenza per tenant, verifica integrità e API; nessuna emissione fiscale o pagamento.

#### r101: Sicurezza esportazione S3

Il download S3 ora applica limiti durante il trasferimento; gli export incompleti vengono bloccati prima del ripristino. Rimane obbligatoria la sospensione delle scritture per un backup coerente.


#### r100 S3 recovery verification
S3 export supports `--verify-source-after` to read back and compare the entire source inventory after export, detecting mutations during capture; cyclic listing pagination is rejected. Source writes must still be stopped: this check is not an atomic DB+S3 snapshot.

### r97 — ripristino offline guidato

Il comando `packsphere-recovery-run` verifica il recovery set e prepara il ripristino locale ed eventualmente S3, senza attivare PostgreSQL o Secret.

PackSphere 0.1.0-r85: verified remote OCI pull/import pipeline and queued administrative execution (operator-configured).

PackSphere 0.1.0-r77 — Five mirror hardening closures: HTTP streaming progress, FTP/S3 progress, bounded admin diagnostic downloads, retention cleanup and crash-durable snapshot pointers. Live multi-pod/S3/FTP validation remains open.

## 0.1.0-r71 — Verifica funzionale dopo il restore
Nuovo comando read-only per verificare health, versione, autenticazione e accesso ai tenant e agli artefatti, con protezione delle credenziali.

**r69:** I bundle offline supportano Secret cifrati AES-256-GCM, con passphrase separata protetta ed estrazione esplicita senza sovrascrittura. Vedere `docs/ENCRYPTED_SECRETS_RECOVERY.md`.

**r68:** I bundle offline possono includere un JSON di configurazione senza segreti (`--configuration`), ripristinato senza applicazione automatica. Vedere `docs/CONFIGURATION_RECOVERY.md`. Le copertine dei PDF mostrano logo e nome PackSphere sopra il titolo.

La pubblicazione OCI registra ora intenzioni persistenti per upload monolitici e riprendibili su storage POSIX.

La manutenzione OCI ora include elenco paginato delle sessioni scadute e conteggio dei byte degli upload attivi (r43).

## Registro audit (0.1.0-r33)

Registro audit riservato agli amministratori: ricerca, paginazione 10 righe, retention 365 giorni, export CSV e purge automatico. Vedi [Guida audit](docs/AUDIT_IT.md).

### r31: prenotazione quote upload
Gli upload generici usano prenotazioni persistenti PostgreSQL prima della finalizzazione, con controllo quote e test. OCI e i repository S3-native non sono ancora integrati. Vedi [note r31](docs/RELEASE_R31_IT.md).

La r28 introduce lock PostgreSQL sugli upload, verifica rigorosa della scadenza dei lease e versione dinamica nella dashboard.

### Sicurezza della coda (r27)
Per PostgreSQL eseguire `migrations/0005_queue_fencing.sql` prima di aggiornare i worker. Il lease fencing impedisce ai vecchi worker di confermare job riassegnati; gli effetti su storage esterno richiedono ancora operazioni idempotenti.

### Backup e disaster recovery
[Backup / disaster recovery](docs/BACKUP_DR_IT.md)

Release r19: tag delle immagini e packaging Linux seguono VERSION/REVISION; eseguire `python scripts/check_release.py` prima del commit.

## Novità 0.1.0-r3

La dashboard iniziale è accessibile su `/` e consente login, scelta tenant, upload, consumi e creazione degli utenti da parte dell’amministratore. Nuovi endpoint di lettura: `/api/me`, `/api/users`, `/api/tenants/{slug}/members`, `/api/tenants/{slug}/events` e `/api/tenants/{slug}/repositories/{project}/{kind}/{channel}/{distribution}/generations`. **Versione sperimentale, non pronta per produzione pubblica**. Consulta [lo stato](STATUS.md).

# PackSphere 0.1.0-r2

![Icona PackSphere](assets/logo.png)

**PackSphere** è una piattaforma cloud-native multi-tenant per ospitare artefatti. La revisione iniziale offre API funzionanti per file hosting, autenticazione, isolamento logico tra tenant, quote, SHA-256 e accounting append-only degli upload. Gli indici APT/RPM, il registry OCI, l'integrazione nativa Apptainer/Singularity, OIDC GitHub e la fatturazione sono **pianificati e non ancora implementati**.

**Autore:** Alessandro De Salvo <braket71@gmail.com> · **Licenza:** EUPL-1.2 · **Versione:** 0.1.0 · **Revisione:** 1 · **Build:** YYYYMMDDhhmmss

## Avvio Docker

Per una **nuova installazione** eseguire questi comandi dalla radice del repository con Python 3 e Docker Compose. Il primo genera credenziali indipendenti in `.env` con permessi 0600, senza mostrarle. Se il file esiste, si ferma senza sovrascriverlo.

```bash
python3 scripts/init_compose_env.py &&
docker compose config --quiet &&
docker compose up --build -d &&
curl --fail --retry 20 --retry-delay 1 --retry-connrefused http://localhost:8000/healthz
```

Aprire `.env` in un editor privato per recuperare la password iniziale di `admin`. Tenere il file fuori da Git e dai log. I campi vuoti di `.env.example` servono per la configurazione manuale. Usare una password PostgreSQL adatta a un URL e una chiave JWT di almeno 32 caratteri casuali. L'accesso iniziale è limitato all'interfaccia loopback. Usare TLS e reverse proxy prima dell'esposizione in rete.

**Per aggiornare** conservare la configurazione e il volume del database. I vecchi segnaposto vengono rifiutati. Se erano in uso, cambiare la password del ruolo PostgreSQL e aggiornare `.env` insieme, sostituire la chiave JWT e cambiare la password dell'amministratore in PackSphere. La rotazione della chiave invalida i token esistenti. Cambiare solo la password di bootstrap lascia invariati gli account già creati.

## Linux nativo

Richiede Python >=3.11, pip e venv su Debian/EL9/EL10: `python3 -m venv .venv && .venv/bin/pip install . && .venv/bin/packsphere`. Configurare `PACKSPHERE_JWT_SECRET`, `PACKSPHERE_BOOTSTRAP_PASSWORD`, `PACKSPHERE_DATABASE_URL`, `PACKSPHERE_STORAGE_ROOT`. I pacchetti RPM/DEB generati dalla CI necessitano ancora di test d'installazione specifici per distribuzione.

Manuali: [Progetto](docs/PROJECT_IT.md) · [Utente](docs/USER_IT.md) · [Amministratore](docs/ADMIN_IT.md) · [Sviluppatore](docs/DEVELOPER_IT.md) · [Installazione](docs/DEPLOYMENT_IT.md) · [Sicurezza](docs/SECURITY_IT.md) · [Roadmap](docs/ROADMAP_IT.md).

**Stato:** versione iniziale sperimentale, non idonea ancora alla pubblicazione come SaaS commerciale. Accounting download, fatturazione e protocolli di repository verranno implementati nelle revisioni successive.

## Wizard di deployment (r2)

Eseguire `python3 scripts/install_packsphere.py --mode docker` e impostare le credenziali amministratore. Supportati anche `podman`, `kubernetes` e `native`. Consultare la [guida](docs/DEPLOYMENT_IT.md) e lo [stato di implementazione](STATUS.md). Questa è una release di sviluppo, non un hosting pubblico pronto per la produzione.

### r4 snapshot e rollback
Gli utenti con permessi di pubblicazione possono usare POST `/api/tenants/{slug}/repositories/{project}/{kind}/{channel}/{distribution}/rollback/{generation}` per riattivare una generazione. I file immutabili sono disponibili sotto `/snapshots/{slug}/{project}/{kind}/{channel}/{distribution}/{generation}/{path}`. In presenza di più writer occorre un filesystem condiviso con lock POSIX affidabili.

### Credenziali CI (sperimentale, r5)

Un amministratore o publisher può creare un token temporaneo con `POST /api/tenants/{slug}/credentials`, indicando `label`, `scope` (`upload` o `publish`) e `lifetime_minutes` (1–43200). Il valore del token è restituito una sola volta; nel database si conserva esclusivamente il digest SHA-256. Sono disponibili gli endpoint `POST /api/ci/{slug}/artifacts/{name}`, `POST /api/ci/{slug}/publish` e `DELETE /api/tenants/{slug}/credentials/{id}` per revoca immediata. Le credenziali sono isolate per tenant e la pubblicazione richiede scope `publish`. **L'interscambio OIDC con GitHub Actions resta da implementare.**

### Endpoint OCI sperimentali (r6)
Vedere [guida OCI (Italiano)](docs/OCI_IT.md) / [OCI guide (English)](docs/OCI_EN.md). Sono supportati upload monolitici e manifest, **non ancora `docker push` standard**.

### 0.1.0-r7 — Prototipo upload OCI ripristinabile

Il registry supporta sessioni di upload autenticato `POST /v2/{tenant}/{project}/blobs/uploads/`, caricamento a blocchi `PATCH` e finalizzazione `PUT ?digest=sha256:...`, oltre a verifica dello stato (`GET`/`HEAD`) e annullamento (`DELETE`). Utilizza storage POSIX locale/condiviso e lock advisory. **Non è ancora certificato per Docker/Podman**: mancano challenge Bearer standard, controlli completi dei descrittori, pulizia delle sessioni e quote distribuite. Vedere `STATUS.md`.

### 0.1.0-r8 (sperimentale)
I manifest OCI richiedono ora che blob e manifest figli referenziati esistano e abbiano dimensioni corrispondenti prima di pubblicare un tag. La conformità del registry e i repository privati **non sono ancora completi**; non esporre questa release a utenti non affidabili.

### Visibilità dei repository OCI (r9)
Un token publisher può configurare `PUT /api/oci/{tenant}/{project}/visibility` con JSON `{ "visibility": "private" }` (oppure `public`). I download OCI privati richiedono un token di servizio del tenant nell’header `Authorization: Bearer ps_...`. Si tratta di un meccanismo provvisorio, **non** del protocollo standard Docker Registry Bearer.

### Token OCI per repository (r10)
`GET /auth/token?service=packsphere&scope=repository:<tenant>/<project>:pull,push` accetta credenziali Basic di un amministratore o membro autorizzato e restituisce un token Bearer firmato valido per 10 minuti. Il token è limitato al repository e alle azioni richieste. Il flusso è ancora sperimentale: negoziazione automatica delle challenge, `docker login` e GitHub OIDC non sono certificati. Per l'utilizzo reale sono necessari TLS e una chiave JWT sicura.

### r11 — OCI challenge e ledger
I repository OCI privati restituiscono Bearer challenge; misurazioni tenant idempotenti sono registrate insieme ai record outbox. Pagamenti e OIDC GitHub non sono ancora disponibili. Vedi [Ledger](docs/LEDGER_IT.md).

### Worker Outbox (r12)
`packsphere-worker --once` verifica e conferma gli eventi Outbox del ledger.
`packsphere-worker --interval 5` elabora periodicamente la coda; Compose e Kubernetes includono un worker dedicato.
Su PostgreSQL viene usato `FOR UPDATE SKIP LOCKED`. Le operazioni esterne devono essere idempotenti. **La gestione di pagamenti, fatture e GitHub OIDC non è ancora implementata.**

### GitHub OIDC (r13)

L'endpoint facoltativo `POST /api/ci/{tenant}/github-oidc/exchange` emette
credenziali temporanee da **10 minuti**, soltanto dopo la verifica crittografica
JWT GitHub (RS256), issuer, audience e policy esplicita tenant/repository/ref.
La funzione è **disabilitata per impostazione predefinita**. Configurare
`PACKSPHERE_GITHUB_OIDC_RULES` come lista JSON di policy, come mostrato nel
README inglese. Il workflow di esempio è in `examples/github-publish.yml`.
Prima della produzione verificare il workflow OIDC reale su GitHub.

### Simulazione billing (r14)
`GET /api/billing/plans` presenta tariffe dimostrative; `GET /api/tenants/{slug}/billing/estimate?plan=developer` richiede autenticazione e restituisce una stima non fatturabile dal ledger. Non sono attivi pagamenti, abbonamenti, imposte o fatture. Le tariffe sono illustrative.

### Aggiornamento r15
Per database PostgreSQL già esistenti, applicare `migrations/0002_outbox_retry.sql` prima di aggiornare. I consumer esterni devono mantenere la propria idempotenza.

### 0.1.0-r16
Aggiunti indici APT multiarchitettura, controlli sui nomi dei pacchetti, verifica SHA-256 degli snapshot e retention con anteprima.

## Firma dei repository (r17)
See [English signing guide](docs/REPOSITORY_SIGNING_EN.md) / [guida italiana](docs/REPOSITORY_SIGNING_IT.md). Signed APT/RPM generations are verified before activation; package-level RPM signing remains pending.

### 0.1.0-r18 — Verifica integrità degli snapshot
La convalida prima del rollback rifiuta file non censiti o mancanti, collegamenti simbolici, voci checksum duplicate e percorsi non sicuri. Il controllo locale non sostituisce le firme dei repository né i collaudi in produzione.

## Backend storage (r20)

Supporto locale, NFS, CephFS e storage S3/Ceph RGW per file generici. Per requisiti e limitazioni degli indici APT/RPM e dei container OCI consultare la [guida storage](docs/STORAGE_IT.md).

### Montaggio WebDAV di sola lettura (r21)

Gli utenti possono generare token dedicati con scadenza e revoca per montare `/dav/` via HTTPS. Gli amministratori possono filtrare una vista multi-tenant e i singoli progetti. Tutte le operazioni WebDAV di scrittura sono vietate. Vedere la [guida WebDAV italiana](docs/WEBDAV_IT.md) e la [guida inglese](docs/WEBDAV_EN.md). Il mount FUSE si ottiene usando il client esterno `rclone`.


### 0.1.0-r23 — Global job admission and upload/quotas
Global queue framework with PostgreSQL admission locking and default concurrency 4 (existing synchronous endpoints are not yet enqueued); persistent admin-controlled upload limit 500 MiB, user default quota 5 GiB (admin unlimited), Ingress 1500 MiB configurable via wizard. Existing DBs: run migrations/0003_jobs_quotas_limits.sql.


### Ripristino della coda globale (r24)
I job usano un lease rinnovabile di un’ora. Un heartbeat mantiene attivi i lavori lunghi; i job scaduti vengono riaccodati automaticamente (fino a tre acquisizioni). Gli amministratori possono consultare tentativi/errori e ritentare tramite `POST /api/admin/jobs/{id}/retry`. Per PostgreSQL esistente applicare `migrations/0004_queue_leases.sql` prima del riavvio dei worker.

### Wizard Kubernetes: manifest granulari Kustomize (r25)

Il wizard crea risorse separate nella cartella `k8s/` con `kustomization.yaml`, installabili tramite `kubectl apply -k k8s/`. Il file `bootstrap-secret.yaml` contiene password e segreti (permessi 0600): **non inserirlo nel repository Git**. Viene mantenuto anche un `deployment.yaml` aggregato per compatibilità.

Variabili del wizard: `PACKSPHERE_INGRESS_CONTROLLER=nginx|haproxy|none`, `PACKSPHERE_INGRESS_CLASS`, `PACKSPHERE_INGRESS_LEGACY_ANNOTATIONS=yes|no`, `PACKSPHERE_INGRESS_MAX_UPLOAD_MIB`; per il posizionamento indipendente `PACKSPHERE_NODESELECTOR_API`, `_WORKER`, `_QUEUE`, `_BACKUP`. I selector hanno sintassi `chiave=valore` separati da virgole.

Sono generate sia `spec.ingressClassName` sia, se abilitate, le annotazioni di classe legacy (`kubernetes.io/ingress.class` e per HAProxy Tech `haproxy.org/ingress.class`). La IngressClass deve esistere nel cluster. Il limite di upload HAProxy deve essere applicato nella configurazione del controller o frontend: non viene simulata un'annotazione body-size non documentata. Il database PostgreSQL è esterno ai manifest attuali, quindi non viene generato un pod database. Prima del deploy validare `kubectl kustomize k8s/` e `kubectl apply --dry-run=server -k k8s/` sul cluster.

## r26 — TLS and documentation / TLS e documentazione
Il Secret TLS Ingress è opzionale (`PACKSPHERE_INGRESS_TLS_SECRET`). Senza indicarlo, l’Ingress utilizza la configurazione TLS predefinita del controller: verificarla. I manuali PDF bilingui utilizzano la copertina fotografica approvata.

### r29: quote OCI
La finalizzazione dei blob OCI è serializzata per tenant su storage POSIX condiviso e controlla i byte dei blob pubblicati su tutti i progetti. Una quota nulla resta illimitata. I file temporanei non vengono conteggiati. Non sono ancora disponibili la prenotazione atomica S3-native né il limite aggregato tra file generici e OCI.

### r30: prenotazioni persistenti dello spazio (sperimentale)
La nuova API `/api/tenants/{slug}/reservations` prenota byte tramite chiave di idempotenza, controlla le quote del tenant e dell'utente, consente consultazione, conferma, annullamento e scadenza. La pulizia amministrativa è disponibile su `/api/admin/reservations/cleanup`. Su PostgreSQL esistente applicare `migrations/0006_storage_reservations.sql`. Il lock transazionale è garantito su PostgreSQL; SQLite è destinato ai test locali. **Gli upload già esistenti non usano ancora automaticamente queste prenotazioni.** Restano l'integrazione OCI/S3 e la riconciliazione contabile.

### r32 — sicurezza dello storage OCI
Lo storage OCI POSIX dispone di ulteriori controlli contro i link simbolici e verifica SHA-256 in lettura e pubblicazione dei manifest. Consultare le [note di sicurezza](docs/R32_SECURITY_IT.md). Le modifiche non equivalgono a una certificazione OCI per la produzione.


### 0.1.0-r34 — Audit purge improvements
Retention (default 365 days) and page size (default 10) are administrator-configurable. Administrators can preview and purge by configured retention, explicit timezone-aware UTC cutoff, or retaining the newest N records. Deletion is bounded per batch and does not modify automatic retention settings. / Retention e paginazione configurabili; purge manuale per data o mantenendo gli ultimi N record, con anteprima.

### Validazione delle ricerche audit (r35)
Gli endpoint amministrativi validano fusi orari, intervalli, esiti e lunghezza dei filtri; `/api/admin/audit/summary` restituisce i totali filtrati per esito. I percorsi registrati oscurano segmenti potenzialmente sensibili. Il primo commit Git dovrà descrivere tutte le funzionalità cumulative, non soltanto l'ultima revisione.

### Sicurezza audit (r36)
Validazione rigorosa delle impostazioni e degli input; purge con date dotate di fuso orario; esportazione CSV limitata a 10.000 record. L’indirizzo IP viene salvato solo se valido.

## Manuali PDF bilingui completi (r37)

I 12 manuali in `docs/PackSphere-*-EN.pdf` e `docs/PackSphere-*-IT.pdf` descrivono utilizzo, amministrazione, installazione, API/sviluppo, sicurezza e architettura. Le copertine riportano versione, build, autore, email, data e repository. Rigenerare dopo ogni modifica al software con `python scripts/build_manuals.py` e verificare con `python scripts/build_manuals.py --check`. Vedere `docs/MANUAL_BUILD_IT.md`.


### Revision 0.1.0-r38 / Revisione 0.1.0-r38
OCI streaming checksum, bounded manifest upload, 24-hour session expiry and resumable upload range validation. Full S3-native registry and production certification remain outstanding.

### Paginazione tag OCI (r40)
L'endpoint `/v2/{tenant}/{project}/tags/list` supporta `n` (1–1000) e `last` (cursore alfabetico esclusivo). In presenza di altri risultati la risposta include `Link: <...>; rel="next"`. I tag modificabili non vengono presentati come risorse immutabili per la cache. Il subset OCI non è ancora certificato per ogni client Docker/Podman.

## r41 — sicurezza OCI
Controlli aggiuntivi per directory, lock, dimensioni degli upload e manifest. Supporto S3-native e quote unificate ancora da completare.


### Manutenzione upload OCI scaduti (r42)
Le credenziali autorizzate alla pubblicazione possono ispezionare `GET /api/oci/{tenant}/{repo}/uploads/maintenance` e simulare/eseguire `POST` con `dry_run=true|false&limit=1..1000`. La pulizia ricontrolla la scadenza sotto lock non bloccante, evitando upload attivi. Solo backend OCI filesystem.

### Pulizia automatica upload OCI (r44)

Il backend OCI POSIX può rimuovere periodicamente le sessioni di upload più vecchie di 24 ore con `packsphere-oci-maintenance --once` (`--dry-run` simula la pulizia). Il servizio Compose dedicato e il CronJob Kubernetes opzionale condividono il PVC con il registry. Vedere `docs/OCI_MAINTENANCE_WORKER_IT.md`; non utilizzare questo worker per storage S3 nativo.

### Pulizia OCI selettiva (r45)

Per simulare la manutenzione di un solo repository usare `packsphere-oci-maintenance --once --dry-run --tenant-id 2 --repository demo`. Il parametro `--max-reclaim-mib 512` limita a 512 MiB lo spazio ammissibile per singola esecuzione; i file che superano lo spazio ancora disponibile vengono saltati e conteggiati. Per eliminare realmente, omettere `--dry-run`. Il worker opera esclusivamente sullo storage OCI POSIX con lock correttamente condivisi.

### Inventario integrità OCI (r46)
Le credenziali abilitate alla pubblicazione possono usare `GET /api/oci/{tenant}/{repository}/integrity?limit=100&after=<sha256hex>`.
La risposta contiene digest, dimensione, verifica SHA-256, cursore e totali per pagina. La scansione è in sola lettura, limitata a 1.000 blob per richiesta. Non sostituisce la riconciliazione atomica delle quote.

### Integrità dei tag OCI (r47)
Con credenziali publisher è disponibile la verifica in sola lettura dei tag e dei manifest:
`GET /api/oci/{tenant}/{repository}/integrity/tags?limit=100&after=<tag>`.
La risposta contiene `tags`, `next`, `count` e `broken`. Non esegue riconciliazione automatica.

### Riepilogo repository OCI (r48)
Le credenziali abilitate alla pubblicazione possono chiamare `GET /api/oci/{tenant}/{repository}/integrity/summary` per consultare conteggi e byte di blob, manifest, tag e sessioni di upload temporanee su storage POSIX. L'inventario dei metadati non verifica i checksum e non riconcilia il ledger del database: per l'integrità dei contenuti usare gli endpoint `/integrity` e `/integrity/tags`.

### OCI maintenance r49
La pulizia pianificata delle sessioni OCI obsolete su POSIX dispone di un servizio Compose e di un CronJob Kubernetes. Gli errori provocano un codice di uscita non zero. Usare `packsphere-oci-maintenance --once --dry-run` per l’anteprima e `--once` per il purge. Occorre un volume POSIX condiviso con flock funzionante; S3 non è supportato.

### Quota tenant condivisa tra artefatti e OCI (r50)

Gli upload generici e la finalizzazione dei blob OCI su POSIX condividono l'ammissione PostgreSQL per la quota del tenant: i byte pubblicati in entrambi i formati contribuiscono allo stesso limite. Le finalizzazioni OCI monolitiche e resumable creano prenotazioni persistenti. Rimane il lock OCI POSIX. Restano da completare il backend S3-native, il fencing delle scritture esterne dopo crash e l'attribuzione della quota OCI al singolo publisher.


### r51 — OCI POSIX recovery

Gli upload OCI POSIX ripristinano l’ultimo offset confermato dopo interruzioni dello stream e sincronizzano le directory dopo la pubblicazione; non è una transazione distribuita tra database e filesystem.

### Recupero temporanei OCI monolitici (r52)
Il worker di manutenzione OCI può eliminare anche i file `.upload-*` obsoleti lasciati da upload monolitici interrotti nelle directory `blobs/sha256/`. Usare `packsphere-oci-maintenance --once --dry-run --staging` per l'anteprima e `packsphere-oci-maintenance --once --staging` per la pulizia. Si applicano anche i filtri per età, tenant, repository, numero e budget di byte. Writer e worker si coordinano tramite `flock` POSIX; il meccanismo richiede lock condivisi affidabili e non copre storage S3-native o riconciliazione transazionale database/filesystem.

### Recupero prenotazioni scadute (r53)
`packsphere-reservations --once --dry-run` mostra le prenotazioni PostgreSQL scadute senza modificarle. `packsphere-reservations --once` le marca come scadute; con `--tenant-id 2 --limit 100` si limita l'esecuzione. Il servizio Compose `reservation-maintenance` esegue la pulizia giornaliera; in Kubernetes si può applicare `deploy/reservation-cronjob.yaml`. Questa procedura libera soltanto le prenotazioni scadute non confermate: non elimina file pubblicati né riconcilia transazioni PostgreSQL/filesystem. Per i database esistenti occorre la migrazione `0006_storage_reservations.sql`.

### Riconciliazione dell'integrità degli artefatti (POSIX)

Eseguire `packsphere-reconcile --tenant-id 1` oppure omettere il parametro per controllare tutti i tenant. Il comando restituisce JSON con file mancanti o corrotti, oggetti SHA-256 orfani, link simbolici non sicuri e dimensioni incoerenti. Codice di uscita 2 in presenza di anomalie, 0 in caso contrario; `--limit 10000` e `--no-hash` limitano il lavoro. Il controllo è di sola lettura: prima di modificare lo storage occorre valutare i casi segnalati. **Non ripara transazioni PostgreSQL/filesystem** e non supporta S3.

### Registro delle intenzioni di pubblicazione (r55)
Il modulo `packsphere.publication_journal` fornisce `begin()` con chiave idempotente per tenant e transizioni verso `stored`, `committed` e `failed`. Prima della scrittura esterna occorre registrare e confermare nel database l'intenzione. Per database PostgreSQL già esistenti applicare `migrations/0008_publication_intents.sql`. `packsphere-publication-recovery --tenant-id 1 --age-seconds 3600` produce un report in sola lettura e non cancella file. **Stato r56:** gli endpoint di upload generico autenticato e CI su storage POSIX registrano ora le intenzioni prima della pubblicazione e ne confermano lo stato dopo la persistenza dei metadati. L’integrazione OCI/S3 e il ripristino transazionale automatico restano da implementare.

### Integrazione journal di pubblicazione (r56)
Gli upload generici utente e CI creano e confermano una intenzione persistente prima della scrittura definitiva su filesystem POSIX. Dopo il commit intermedio viene ripetuto il controllo di quota e di unicità del nome. Metadati, uso e stato committed vengono confermati insieme. In caso di arresto rimangono record prepared recuperabili tramite `packsphere-publication-recovery`. Non sono previsti purge o riparazioni distruttive automatiche.

### Recovery verificato delle pubblicazioni POSIX (r58)

`packsphere-publication-recovery --dry-run` simula la riconciliazione del journal degli artefatti generici. `packsphere-publication-recovery --apply-verified` conferma soltanto le operazioni non concluse e sufficientemente vecchie quando sono presenti sia i metadati dell'artefatto nel database sia il file regolare, con dimensione e SHA-256 corretti. Non cancella né ricrea dati. Le operazioni OCI sono escluse fino alla registrazione persistente dell'identità del repository. Usare `--age-seconds` e interrompere le scritture durante le operazioni amministrative di riparazione.

### Recovery verificato delle pubblicazioni OCI POSIX (r59)

Su PostgreSQL esistente applicare `migrations/0009_oci_publication_repository.sql`. I nuovi upload OCI salvano nel journal anche il repository di destinazione. Usare `packsphere-publication-recovery --oci --dry-run --age-seconds 3600` per l'anteprima e `packsphere-publication-recovery --oci --apply-verified --age-seconds 3600` per confermare soltanto blob OCI presenti e verificati (dimensione e SHA-256). Sospendere le pubblicazioni concorrenti durante il recovery amministrativo. Nessun file viene creato o eliminato; le vecchie intenzioni prive del repository rimangono in revisione manuale. Non include S3 o il fencing distribuito.

### r60 recovery
Il recovery delle pubblicazioni applica il filtro di età prima dei limiti di paginazione e restituisce codice 2 se una pubblicazione non può essere verificata in sicurezza. Non cancella oggetti.


Release r61: Worker programmato di recovery POSIX verificato, con anteprima, conferma esplicita, monitoraggio e deployment Compose/CronJob opzionale. Recovery S3 non supportato.


PackSphere 0.1.0-r66: Scheduled recovery now allocates its global scan budget between OCI and generic artifacts to prevent format-level starvation.


### 0.1.0-r66 — Verified offline SQLite backup restoration
- Add `packsphere-backup-restore` verification and safe offline restore to a new SQLite file.
- Enforce catalog SHA-256/size, SQLite integrity checks, no-overwrite destination and fsync.
- Add repeatable restore/corruption regression tests and bilingual restore guidance.


## r65 — Verified POSIX artifact snapshots
Il nuovo comando `packsphere-artifact-snapshot` crea e verifica snapshot degli artefatti POSIX e ripristina in una directory nuova; il backup non è coordinato transazionalmente con PostgreSQL.


## r66 — Offline coordinated recovery bundle
New `packsphere-offline-bundle` creates, verifies and stages a combined database dump + POSIX artifacts under an operator-enforced write freeze. PostgreSQL import, S3 and live snapshot atomicity remain out of scope.


## 0.1.0-r67 — Verified offline PostgreSQL bundle restore

Bundle restore can optionally stage POSIX artifacts and import a custom PostgreSQL dump into a separate empty database, with explicit source identity checks, verification, and single-transaction restore. Real PostgreSQL validation remains required.


### r70 staged disaster-recovery preflight

After restoring an offline bundle, run `packsphere-offline-bundle inspect-restored /path/to/restored` to inspect the database, artifact files, and allowlisted settings without activating the installation or decrypting secrets. To copy the allowlisted settings to a new 0600 file for operator review, use `packsphere-offline-bundle stage-configuration /path/to/restored /secure/new-settings.json`. This never alters a running instance. Inspecting a staged PostgreSQL dump verifies its header, not a complete live restore. Complete the activation smoke tests separately.

### Remote repository mirroring (r73)
Il nuovo servizio `packsphere-mirror` replica sorgenti HTTP(S), WebDAV(S), FTP(S), S3, rsync e SCP in snapshot POSIX atomici. Vedere [docs/MIRROR_IT.md](docs/MIRROR_IT.md) per configurazione e limiti. La pubblicazione integrata e la gestione via UI sono ancora da completare.


**r75:** Mirror runs execute asynchronously in Global Queue; administrators can view job status and retry failed runs. Start `packsphere-queue`.

**r76:** Mirror jobs publish bounded per-job file/byte progress and terminal results; administrators can inspect `GET /api/admin/mirrors/jobs/{id}/report`. Reports do not retain source URLs, credentials or file names. Execution across several pods still requires shared storage with working advisory locks.


PackSphere r78: mirror snapshots now include SHA-256 inventories; `packsphere-mirror --config ... --root ... --verify-current` checks CURRENT, source redirects are restricted, S3 destination duplicates are refused, and inventory retention follows snapshots.

## r79 — Accesso tenant ai mirror
Elenco, inventario e download autenticati e in sola lettura; rinnovo del lease prima della pubblicazione. Il fencing distribuito richiede collaudo.


### Accesso mirror APT e DNF/YUM (0.1.0-r80)
Mirrored APT Release/InRelease/Packages and RPM repodata can be served unchanged from a verified read-only tenant snapshot at `/repositories/mirrors/{tenant}/{mirror}/{path}`. GET and HEAD accept a tenant-scoped `ps_` service token using bearer authentication or HTTP Basic with username `token`; configure credentials in apt auth.conf or DNF configuration instead of embedding them in the URL. No metadata signing, repository metadata regeneration, or OCI mirroring is performed. HTTPS is required for production.


### Sicurezza del mirroring (0.1.0-r82)

Gli inventari HTTP sono validati integralmente prima dei download; i redirect di manifest HTTP e liste WebDAV devono restare nell’origine e nel percorso configurati; vengono applicati un limite di 100.000 file e controlli sulle collisioni di percorsi delle sorgenti. Il fencing distribuito e la replica OCI non sono ancora conclusi.

**Mirroring r82:** le sorgenti HTTP/HTTPS che pubblicano SHA-256 in `mirror-index.json` possono riutilizzare file invariati da uno snapshot locale già verificato. Si riducono i trasferimenti remoti, mentre il limite dimensionale rimane applicato allo snapshot complessivo. Il lease del job viene ricontrollato immediatamente prima dell'aggiornamento di `CURRENT`.

## Import layout OCI e lock dei mirror PostgreSQL (r83)

È disponibile `packsphere-oci-layout-import` per convalidare e importare manualmente layout OCI attraverso le API del registry autenticato, mantenendo quote e autorizzazioni. I worker usano advisory lock PostgreSQL per escludere esecuzioni concorrenti dello stesso mirror. Dettagli e limiti in `docs/OCI_MIRROR_IMPORT_IT.md`; la replica automatica OCI e il fencing sullo storage restano aperti.

### Replica OCI pianificata (r86)

Le definizioni in `<storage_root>/oci-replicas/<nome>.json` ammettono `interval_seconds` (300–2592000). I worker Global Queue attivi verificano circa ogni minuto le repliche da accodare; PostgreSQL coordina la pianificazione tra worker. Omettere il parametro per le repliche soltanto manuali. Consultare `docs/OCI_REPLICATION_IT.md`. Rimangono aperti il fencing definitivo sul filesystem condiviso e il collaudo multi-nodo.

### Barriera di pubblicazione (r87)

Il worker richiede un lease PostgreSQL valido e mantiene il lock sulla riga del job durante la modifica di CURRENT. SQLite è rifiutato per i worker distribuiti. Non equivale al fencing fisico dello storage in caso di partizione di rete.

### Recupero da pubblicazione mirror rifiutata (r88)

Il worker elimina esclusivamente lo snapshot e l’inventario non pubblicati quando il lease scade o la barriera rifiuta l’aggiornamento. CURRENT rimane invariato. Un errore successivo allo scambio del puntatore richiede riconciliazione manuale: non equivale a fencing fisico.


## r90 – Full mirror integrity audit

Added `packsphere-mirror-audit` for non-destructive fleet-wide verification, safe JSON reports and CI exit codes. Physical fencing, S3 disaster recovery, signature completion, billing and live multi-node tests remain open.

## r91: esportazione offline blob tenant S3

Nuovo comando `packsphere-s3-recovery export|verify` per S3/Ceph RGW; servono writer sospesi. Il restore verso un bucket di destinazione con chiavi assenti verifica il contenuto riletto; il disaster recovery completo resta aperto.

Recovery S3: usare `packsphere-s3-recovery verify-target BUCKET EXPORT --strict` per rilevare anche oggetti tenant inattesi sul bucket di destinazione. Sospendere tutti i writer durante il controllo.

### Set di ripristino offline coordinato (r95)
Fermare **tutti** i writer prima di acquisire sia il bundle database/POSIX sia l'export S3 dei blob tenant. Creare quindi l'attestazione e verificarla:

```sh
packsphere-recovery-set create recovery.tar /secure/s3-export /secure/recovery-set.json --writers-stopped
packsphere-recovery-set verify /secure/recovery-set.json recovery.tar /secure/s3-export
```
L'attestazione verifica integralmente entrambe le copie e non sovrascrive file esistenti. Il blocco delle scritture è una responsabilità dell'amministratore: la procedura **non** crea uno snapshot atomico online, non include tutti i namespace OCI su S3 e non certifica il fencing distribuito.

### 0.1.0-r98 — coordinated offline PostgreSQL import (operator-controlled)
The recovery-run CLI supports --postgres-source and --postgres-destination together, importing the verified PostgreSQL dump into an existing empty separate database after local verification and S3 preflight, before optional S3 transfer. Import does not activate secrets/configuration. A remote S3 failure can occur after database import; inspect the retained staging and rerun S3 recovery explicitly. Writes must remain quiesced. This does not provide atomic recovery or physical fencing.

### r99 — verified recovery resume
An interrupted S3 restore can now resume using its existing local staged directory only when a persisted, checksummed checkpoint matches the verified recovery set. No automatic PostgreSQL reimport or credentials activation occurs. This does not provide online atomic backup or physical distributed fencing.

### S3 recovery verification safeguards (r102)
La verifica remota del recovery S3 limita i byte effettivamente ricevuti: contenuti più grandi o più corti dell’inventario vengono rifiutati durante verifica sorgente, destinazione e ripresa.

### Verifica S3 in streaming (r103)
Le verifiche S3 di sorgente, destinazione e ripresa calcolano SHA-256 sui blocchi ricevuti e rispettano la dimensione attesa senza duplicare gli oggetti su disco temporaneo. Rimangono necessari backup coerenti offline e collaudi su infrastruttura reale.

## Protezioni delle pubblicazioni r105

Il barrier PostgreSQL verifica nuovamente la connessione e la titolarità del lease dopo lo scambio del puntatore sul filesystem. In caso di perdita di connessione o lease, il job segnala un errore e lo snapshot già pubblicato resta disponibile per riconciliazione. Non costituisce un fencing fisico di un writer isolato su CephFS/NFS; i collaudi distribuiti restano necessari.


## 0.1.0-r114 — Verifica recupero
Controllo di readiness offline in sola lettura, con rifiuto conservativo e attestazione dello staging; richiede verifiche esplicite dell’operatore. Nessuna attivazione automatica. Vedere docs/RECOVERY_READINESS_R114_IT.md.

## Recovery rehearsal r115

See `docs/RECOVERY_DRILL_R115_EN.md` and `docs/RECOVERY_DRILL_R115_IT.md` for the read-only offline recovery drill.


PackSphere 0.1.0-r119: local fail-fast recovery staging exclusion using inode-stable, mode 0600 flock locks; see docs/RECOVERY_EXCLUSION_R119_EN.md and docs/RECOVERY_EXCLUSION_R119_IT.md. This does not provide multi-node fencing or online backup consistency.


## 0.1.0-r120 — Rafforzamento attestazione acquisizione coordinata
Il coordinatore richiede verifica positiva, sincronizzazione della directory dell’attestazione, controllo finale delle scritture sospese e pulizia fail-closed. Non costituisce backup online né fencing fisico distribuito. Vedere docs/COORDINATED_CAPTURE_R120_IT.md.


### 0.1.0-r126: revisione amministrativa delle bozze
See docs/BILLING_REVIEW_R126_EN.md and docs/BILLING_REVIEW_R126_IT.md for immutable non-fiscal review workflow, digest-checked event history and optimistic concurrency.

## r132 inserimento massivo riferimenti esterni
Vedere docs/BILLING_BATCH_R132_IT.md. Nessuna verifica bancaria o emissione fiscale.


## 0.1.0-r136
Trusted APT/RPM metadata signer allowlist and rotation/revocation verification (policy opt-in); see docs/SIGNING_POLICY_R136_EN.md and docs/SIGNING_POLICY_R136_IT.md. Not production-certified.


## 0.1.0-r137 — enforced repository signer policy

Configurazione dei firmatari attivi/revocati tramite variabili PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE/RETIRED; controlli fail-closed prima della pubblicazione e del rollback. I collaudi su client reali e firme di singoli RPM restano aperti.

Release 0.1.0-r138: enforced RPM package signature validation whenever repository signer policy is configured. / Verifica obbligatoria delle firme dei pacchetti RPM con policy firmatari configurata.


## 0.1.0-r141 — Isolated RPM trust / Trust RPM isolato

RPM package signature checks now use a temporary RPM trust database containing only fully fingerprint-validated administrator-supplied public keys (`PACKSPHERE_RPM_TRUSTED_KEY_DIR`) when an active policy is configured. Local tests pass; end-to-end DNF, centralized key lifecycle and global transactional audit remain open. See `docs/RPM_ISOLATED_TRUST_R141_EN.md` and `docs/RPM_ISOLATED_TRUST_R141_IT.md`.


## 0.1.0-r143
Protezione permessi chiavi RPM, directory simboliche e mutazioni durante la verifica; vedere docs/RPM_HARDENING_R143_IT.md. Non certificata per la produzione.

### r144 protezione chiavi RPM
Con la policy di firma RPM, il controllo del fingerprint GPG e l'importazione RPM usano gli stessi byte della chiave pubblica copiati in un file privato. Vedere `docs/RPM_FROZEN_TRUST_R144_IT.md`. Restano aperte altre attività di sicurezza e i collaudi reali.

### r145 — isolated APT signature trust / verifica APT isolata
When a repository signer policy is configured, APT signature verification uses only pinned operator-provided public keys from `PACKSPHERE_APT_TRUSTED_KEY_DIR` in a temporary GnuPG home; missing, unsafe, duplicate, revoked or unexpected keys cause rejection. / Con policy di firma configurata, la verifica APT utilizza esclusivamente le chiavi pubbliche autorizzate in un ambiente GnuPG temporaneo; chiavi mancanti, insicure, duplicate o revocate causano il rifiuto. This does not complete transactional audit or production certification.

PackSphere r148: strict production evidence mode (`--strict --report-dir`) and case-insensitive duplicate signing-policy validation; this does not certify infrastructure.

- r149: attested S3 configuration may be applied explicitly during recovery staging after verified object restore; remote post-check and operator activation remain necessary.


PackSphere 0.1.0-r150: S3 configuration remote postcheck and conservative idempotent resume; no automated activation.

### r151: ripristino dell'assenza delle impostazioni S3
Il restore coordinato supporta `--delete-absent-bucket-configuration` solo insieme a `--apply-bucket-configuration`. Elimina **solo proprietà reversibili supportate** quando la sorgente attestata ne conferma l'assenza. Il versioning non è reversibile: configurazioni di destinazione incompatibili sono rifiutate. L'eliminazione è esplicita e non atomica, seguita dalla verifica remota; dopo errori parziali serve riconciliazione manuale. Non ripristina ACL, IAM e non realizza backup online coerente.

### r152 autenticazione delle evidenze
Vedere [autenticazione delle evidenze](docs/AUTHENTICATED_PRODUCTION_EVIDENCE_R152_IT.md) per la verifica HMAC opzionale e i limiti operativi.

## Testimone di coerenza delle sorgenti locali

Le acquisizioni offline coordinate possono usare `verify_local_sources=True` per calcolare hash di database e artefatti prima e dopo la raccolta. La verifica rileva modifiche o aggiunte durante il backup e rifiuta file non sicuri, invalidando l’attestazione in caso di differenze. Non sostituisce il blocco distribuito delle scritture e non realizza backup online senza interruzioni.

### r155 protezione verifica sorgenti locali

Il controllo facoltativo `verify_local_sources=True` per le acquisizioni offline utilizza descrittori di directory, rifiuta link simbolici e file speciali e rileva modifiche alle directory durante la scansione. Resta obbligatorio il freeze esterno dei writer; non garantisce backup online coerenti.

### Backup PostgreSQL online (r156)

`python -m packsphere.postgres_online_backup /secure/database.dump` produce un archivio PostgreSQL custom coerente tramite snapshot MVCC senza fermare le scritture sul database. Richiede `pg_dump` e credenziali libpq esterne agli argomenti, ad esempio `PGPASSFILE`. **Non** garantisce la coerenza con S3/POSIX; per il disaster recovery completo rimane necessario il freeze esterno coordinato. Nessun ripristino o riavvio automatico.

### Ripristino degli archivi PostgreSQL (r157)

È disponibile `packsphere.postgres_online_backup.restore(archive, target_database_url=...)` per un database di destinazione esplicito. Le credenziali devono essere fornite tramite ambiente libpq, mai nell’URL. Il ripristino ispeziona l’archivio custom, usa `pg_restore --single-transaction`, senza `--create` o `--clean`, e non riattiva l’installazione. Usare un database vuoto e isolato, controllato dal DBA. Non è un recovery atomico con S3/POSIX.


### r159 OCI publication safety
La replica OCI remota controlla lock PostgreSQL e lease del job prima e dopo la pubblicazione. I guasti durante l’importazione richiedono riconciliazione manuale: non è fencing fisico.

### Backup e ripristino autonomo PostgreSQL (r161)
Il flusso backup/ispezione/ripristino PostgreSQL è disponibile tramite una CLI unica. `python -m packsphere.postgres_online_backup backup /secure/database.dump` crea uno snapshot MVCC online; `python -m packsphere.postgres_online_backup inspect /secure/database.dump` verifica l'indice dell'archivio custom; `python -m packsphere.postgres_online_backup restore /secure/database.dump --target-database-url postgresql://db/isolated` ripristina verso un database vuoto e isolato predisposto dal DBA. Resta valida la vecchia sintassi per il solo backup. Non sono previste riattivazione automatica, pulizia di database esistenti né garanzie di coerenza S3/POSIX. Necessario il collaudo operativo PostgreSQL reale.

### 0.1.0-r163 — Administrative closeout CLI / Esportazione chiusura amministrativa

`python -m packsphere.billing_closeout_cli export 1 /secure/closeout.json` produces a tenant-isolated administrative snapshot (PostgreSQL REPEATABLE READ). `python -m packsphere.billing_closeout_cli verify /secure/closeout.json` validates integrity offline. Non-fiscal; no bank payment verification / Non fiscale; nessuna verifica bancaria.

**r164:** La riconciliazione offline dei mirror ora legge i metadati con descrittori sicuri, rifiutando link simbolici e modifiche concorrenti. È sempre necessario fermare i writer.


### r165 / Sicurezza operativa
La simulazione di manutenzione OCI non crea file di lock; i controlli dopo il ripristino non seguono redirect con credenziali. Necessari test reali prima della produzione.

### Sicurezza del database di destinazione PostgreSQL (r166)

Il comando `restore` controlla ora che il database di destinazione non contenga relazioni applicative. L’opzione esplicita `--allow-existing` esclude il controllo; il database deve comunque essere isolato dalle scritture concorrenti. Non garantisce coerenza con S3/POSIX.


### r167 — Transactional receipt audit
Billing receipt creation and batch insertion now write an audit record in the same database transaction. Failure to persist the audit record aborts receipt writes (fail-closed); idempotent replays do not duplicate audit events. Audit event() supports commit=False for transaction owners. External payment verification and tax invoicing remain out of scope.

### r169 — Audit transazionale del billing amministrativo
Creazione bozze, revisione e registrazione di ricevute amministrative singole o multiple registrano audit nella stessa transazione. Gli errori comportano rollback esplicito e permettono retry sicuri. Non è un sistema di fatturazione fiscale né certifica pagamenti bancari.

### r171 — Transactional outbox operations / Operatività outbox transazionale
The usage-ledger outbox now has a dedicated operator CLI (`python -m packsphere.outbox_cli`) with `stats`, `dispatch`, tenant-scoped `dead-letters` and confirmed `requeue`. Retries and dead-letter handling remain durable and idempotency relies on event keys. Use trusted administrator access; the CLI does not replace external payment providers or multinode infrastructure tests.

La coda transazionale di utilizzo dispone ora di una CLI operativa con statistiche, invio degli eventi, ispezione dei dead-letter filtrata per tenant e reinserimento esplicito tramite `--confirm`. Non rappresenta billing fiscale e non sostituisce i collaudi multinodo.

## r175 — Autorizzazione GitHub OIDC
Vincoli esatti per tenant/repository/ref/workflow/evento/scope e rifiuto dei trigger non sicuri; vedere docs/GITHUB_OIDC_R175_IT.md. Integrazione reale GitHub non certificata.


### Verbale delle esercitazioni offline di ripristino (r176)
Eseguire `python -m packsphere.recovery_drill ATTESTAZIONE BUNDLE EXPORT_S3 DESTINAZIONE_NUOVA --report /secure/drill-report.json` per una simulazione senza attivazione e un verbale JSON durevole, creato senza sovrascritture. La funzione `packsphere.recovery_drill.verify_report(path)` ne verifica offline la struttura e il digest SHA-256. Il digest non è una firma digitale e non certifica PostgreSQL, S3, failover o fencing fisico. Una prova offline positiva non autorizza la riattivazione in produzione.

Offline CLI verification: `python -m packsphere.recovery_drill verify-report /secure/drill-report.json`.


### Ripristino atomico dei journal di pubblicazione (r177)
Il worker di recovery delle pubblicazioni elabora ora i journal generici e OCI in un'unica transazione database: tutte le transizioni verificate vengono confermate insieme oppure annullate. Un errore durante la verifica OCI annulla anche le transizioni generiche preparate nello stesso ciclo. Il dry-run esegue un rollback esplicito. La pubblicazione sul filesystem esterno non fa parte della transazione e richiede writer cooperativi e collaudi multinodo.


Riconciliazione S3 (r178): `python -m packsphere.s3_recovery reconcile BUCKET_ORIGINE BUCKET_DESTINAZIONE EXPORT --source-endpoint-url URL --target-endpoint-url URL`. Verifica in sola lettura dei byte; i writer sorgente devono essere arrestati.


## r182 — OCI layout validation

Verifica offline dell’image-layout OCI: `python -m packsphere.oci_layout_verify /percorso/layout` controlla digest dei manifest, configurazioni e layer raggiungibili senza credenziali, rete o pubblicazione; output JSON e codice 0 in caso di successo, 1 per layout non valido. Non certifica registry reali o fencing distribuito.


## r183 operator commands

`python -m packsphere.mirror_audit --root /srv/mirrors --max-mirrors 10000`

`python -m packsphere.backup_integrity /secure/database.dump --sha256 EXPECTED_HEX`

`python -m packsphere.backup_inventory --root /secure/backups`

All these commands are read-only; they do not fence live writers or provide global online backup consistency.

### Rafforzamenti architetturali r185

Rinnovo e completamento dei job PostgreSQL bloccano la riga; il recupero dei lease scaduti salta le righe occupate. I lock transazionali di pubblicazione usano uno spazio di chiavi diverso dai lock di sessione, evitando auto-deadlock. Per il recovery-set offline, `create`, `verify` e `preflight` accettano `--hmac-key-file`; `verify` e `preflight` accettano `--require-authentication`. Proteggere la chiave (`chmod 600`). Non sostituisce snapshot online coerenti, fencing fisico o test di failover in cluster.

Coda HA: `max_concurrent_jobs` deve essere un intero compreso fra 1 e 128; i valori non validi impediscono la presa in carico e rilasciano la transazione.

### Sicurezza dei tentativi della coda HA (r190)
Durante l'ammissione, i job in coda che hanno esaurito i tentativi vengono marcati come falliti senza assegnare nuovi lease. L'operazione usa il lock di ammissione PostgreSQL e il blocco delle righe; i job successivi rimangono assegnabili. Questo non sostituisce il fencing dello storage.


### 0.1.0-r191 — Mirror release ownership
Il lock advisory del mirror viene ora verificato anche al rilascio: un unlock non posseduto fallisce in modo esplicito, con rollback. Nessun unlock viene tentato su connessioni invalidate. La protezione non costituisce fencing fisico su CephFS/NFS.


### r193: rafforzamento rilascio lock
Errori di unlock o commit invalidano la connessione PostgreSQL, evitando il riutilizzo di una sessione dallo stato incerto. Il fencing fisico dello storage resta da completare.

## Autenticazione catalogo backup

The r194 backup catalog HMAC authentication binds inventory entries to a separately provisioned secret, and `backup_integrity --catalog-key-file` refuses unsigned or modified inventory data. This is an offline DR integrity improvement, not coherent PostgreSQL/POSIX/S3 snapshots or physical fencing.

**r196:** L'inventario locale dei backup mantiene aperti i descrittori della directory e degli archivi e rifiuta sostituzioni del percorso o modifiche durante la scansione. Non sostituisce uno snapshot DR coordinato.

**r198:** I lettori dei cataloghi di backup applicano controlli rigorosi condivisi sui metadati; la verifica dei singoli archivi rifiuta hardlink. Non garantisce atomicità del disaster recovery tra sistemi.

**r199:** Recovery checkpoint reads now enforce no-follow, single-link inode and strict schema checks before readiness assessment.

**r202:** L'inventario dello staging di disaster recovery usa descrittori vincolati, rifiuta collegamenti fisici multipli e rileva modifiche concorrenti; recovery multinodo non ancora certificato.

### r212 — bounded portfolio snapshot
Read-only tenant-scoped administrative portfolio snapshot endpoint: `GET /api/tenants/{slug}/billing/portfolio/snapshot?through_id=&page_size=100&max_records=10000`. Aggregates verified paginated settlement totals with a bounded record count, high watermark, page digests and whole-result SHA-256. Does not verify banking settlement or fiscal invoices.

### r213 — evidenze amministrative portabili del portafoglio

L'endpoint `GET /api/tenants/{slug}/billing/portfolio/snapshot?include_evidence=true` esporta tutte le pagine entro i limiti configurati e nel solo tenant autorizzato. La funzione `packsphere.billing_portfolio.verify_portfolio_evidence(snapshot)` verifica offline catena delle pagine, digest dei singoli settlement, totali e digest complessivo. SHA-256 **non autentica l'origine**, non certifica pagamenti o documenti fiscali. La risposta API predefinita rimane invariata.

#### Evidenze del portafoglio autenticate (r214)
Esportazione amministrativa PostgreSQL: `python -m packsphere.billing_portfolio_cli export TENANT_ID evidence.json --hmac-key-file /private/key`. Verifica offline: `python -m packsphere.billing_portfolio_cli verify evidence.json --hmac-key-file /private/key --require-authentication`. La chiave deve risiedere in un file privato regolare di almeno 32 byte. Non è fatturazione fiscale e non certifica l'avvenuto pagamento bancario.

### Recovery readiness / rehearsal r215
Both `python -m packsphere.recovery_readiness` and `python -m packsphere.recovery_drill` support `--hmac-key-file KEY` and `--require-authentication`. Readiness performs shared-lock staging verification, rejecting concurrent restoration; no remote changes or activation are performed.

### Errore di acquisizione del fencing PostgreSQL (r216)

Se la connessione cade durante l'acquisizione o il commit del lock advisory,
la connessione viene invalidata per evitare che una sessione con lock incerto
sia riutilizzata dal pool. Il job mirror/OCI non entra nella sezione protetta.
Restano necessari i collaudi del fencing fisico e del failover multinodo.

**r217 fencing PostgreSQL:** i job di mirror e replica OCI invalidano la sessione DB se il lock non può essere verificato, evitando il riutilizzo di connessioni con proprietà incerta. Non sostituisce il fencing fisico né certifica il failover HA.

**r218:** lo scheduler delle repliche OCI analizza i job precedenti una sola volta per ciclo, mantenendo la serializzazione PostgreSQL tra nodi e il controllo degli intervalli.


### 0.1.0-r219 — OCI replica schedule reconciliation
Use only the latest non-dry-run job to decide whether a replica is pending; historical queued/running jobs cannot indefinitely suppress a replica after a newer terminal attempt. Tests cover both historical and current pending jobs. Multinode failover remains unverified.

### 0.1.0-r220 — Safer OCI replica scheduling

Scheduler now rejects invalid job names, fails closed for unknown last-job states and requires timezone-aware scheduling timestamps; this prevents ambiguous admission decisions.


**r230:** Transactional outbox worker now drains the current batch on SIGTERM/SIGINT before exit and closes its database engine. / Il worker outbox completa il batch corrente prima dello stop e chiude le connessioni al database.

### Outbox diagnostics (r232)

Use `python -m packsphere.outbox_cli stats --tenant 1` to inspect one tenant; `inspect --tenant 1 --event-id 2` checks a dead letter without modifying it. `requeue --tenant 1 --event-id 2 --confirm --validate` refuses to replay an event that no longer agrees with the usage ledger. Without `--validate`, the legacy replay behavior is retained. These commands do not confirm external delivery.

### Revisione dead-letter per tenant (r233)

Usare `python -m packsphere.outbox_cli review --tenant 1 --limit 100` per controllare senza modifiche. Aggiungere `--confirm` per riaccodare atomicamente il batch selezionato soltanto se ogni evento corrisponde al ledger. Non equivale a consegna esterna; i consumer devono deduplicare `event_key`.


PackSphere r234: export and verify tenant-scoped audit evidence offline with `python -m packsphere.audit_cli evidence FILE --tenant ID --hmac-key-file KEY` and `verify-evidence FILE --hmac-key-file KEY --require-authentication`. This is an administrative audit evidence feature, not a certification of complete transactional coverage.

Archivio audit multipagina (r235): vedere docs/AUDIT_ARCHIVE_R235_IT.md.


### Accettazione recovery r238
See `docs/RECOVERY_LIVE_ACCEPTANCE_R238_EN.md` and `docs/RECOVERY_LIVE_ACCEPTANCE_R238_IT.md` for the read-only S3 live acceptance gate.

## r242 — OCI offline layout verification (IT)
Validazione JSON rigorosa, lettura pinning senza seconda apertura dei manifest, controllo hardlink e inode per blob e metadati. Il controllo verifica i layout locali senza effettuare operazioni remote; la compatibilità dei layout legacy è preservata.

#### Verifica delle anteprime non fiscali (r243)
`packsphere.invoice_drafts.verify(preview)` verifica schema, intervallo UTC, tariffe del piano, importi delle righe, imposte, totali e SHA-256. Non produce fatture fiscali, non dimostra un pagamento e non certifica autonomamente le quantità del ledger.

### r244 — Immutable non-fiscal draft lifecycle

The tenant-scoped draft list now supports `after_id`, `through_id` and `limit` (1–500), providing stable, bounded cursor pagination. `GET /api/tenants/{slug}/billing/drafts/{draft_id}` retrieves one stored immutable preview and returns 404 if absent or from another tenant. Both routes verify stored document integrity on read. Previews remain non-payable and non-fiscal. No changes to existing stored records or schema are required.

### r246 — Complete PostgreSQL logical recovery evidence
The PostgreSQL DR evidence CLI supports `capture --all-tables` for all public application tables with authenticated full-inventory comparison and automatic rejection of missing/extra tables. Previous four-table v1 evidence remains supported. Source capture requires writer quiescence; neither POSIX/S3 consistency nor external failover is certified.

### Evidenze PostgreSQL DR v3
Capture PostgreSQL table contents, public schema columns and sequence state using `python -m packsphere.recovery_pg_evidence capture SOURCE_URL evidence.json --hmac-key-file key --include-schema`, then compare with `verify DEST_URL evidence.json --hmac-key-file key`. Requires a quiesced source/target; sequence values are not MVCC snapshots and can change concurrently. This does not certify distributed PostgreSQL/POSIX/S3 atomicity.


### r248 post-restore smoke
Read-only deployment identity and revision validation via `python -m packsphere.post_restore_smoke https://HOST --token-file /secure/token --expected-revision 248`. Credential files are read by pinned private inode, with hardlink/symlink, mutation and size checks. No production environment changes.

### r249 ciclo di vita worker prenotazioni storage
`python -m packsphere.reservation_worker --once --dry-run` mostra le prenotazioni scadute senza modifiche. La modalità periodica gestisce SIGTERM/SIGINT terminando il batch corrente prima dell'uscita, senza iniziare altri cicli. Il worker scade solo prenotazioni di quota, non cancella artefatti pubblicati. Per coordinamento multiworker serve PostgreSQL.

#### r250 ciclo di vita worker di manutenzione
`python -m packsphere.backup_worker --once` esegue un ciclo di backup; senza `--once` esegue i cicli periodicamente quando abilitato. `python -m packsphere.audit_worker --once` esegue un ciclo di retention audit; `--interval-hours 24` configura la periodicità. Entrambi terminano il ciclo corrente alla ricezione di SIGTERM/SIGINT, interrompono l'attesa e chiudono il motore del database. Il backup schedulato richiede **un solo leader**: usare un CronJob con `concurrencyPolicy: Forbid` o una sola istanza, non repliche concorrenti.

### r251: arresto dei worker
I worker OCI maintenance e mirror, in modalità periodica, intercettano SIGTERM/SIGINT, completano il ciclo corrente e terminano senza iniziare altri cicli. La modalità `--once` conserva il comportamento precedente.

## r254 — Miglioramenti workflow
Verifica delle ricevute in streaming e rilevamento della sostituzione delle directory nei batch OCI. Non costituiscono certificazione HA/DR distribuita.

### Revisione r266 — integrità di tre confini operativi
- Queue: rollback garantito delle transazioni anche in caso di errore durante rinnovo/finalizzazione lease.
- Audit: l'inserimento atomico rifiuta metodi non mutanti e status HTTP non validi senza alterare la transazione del chiamante.
- DR PostgreSQL: i report legacy v1 devono includere tutte le quattro tabelle fondamentali; gli inventari incompleti sono respinti prima della connessione alla destinazione.
- Verifiche: 48 test selezionati superati. Non sostituiscono test multinodo o la suite integrale.

### r267 — Inserimento job nella transazione applicativa
`packsphere.jobqueue.enqueue_in_transaction(db, kind, payload, owner_id)` inserisce
un job e ne assegna l'ID senza effettuare commit: la transazione del chiamante
può includere modifica applicativa, evento audit e job atomici. La funzione
`enqueue()` mantiene il comportamento precedente (commit autonomo).

### PostgreSQL recovery URLs (r300)

Recovery live checks and content snapshots accept the deployment URL scheme
`postgresql+psycopg://`. Plain `postgresql://` URLs use the packaged psycopg 3
driver; explicit `postgresql+psycopg2://` requires separately installed psycopg2.
No credentials or deployment settings are changed by this compatibility fix.
Incomplete signed v1 inventories continue to fail before any database access.

### Authenticated offline recovery benchmarking (r301)

`python -m packsphere.recovery_benchmark` provides `run`, `verify` and `history`:
monotonic rehearsal timing, enforceable budget exit codes, HMAC-authenticated
reports and same-bundle history comparison. See `docs/RECOVERY_BENCHMARK_EN.md`
and `docs/RECOVERY_BENCHMARK_IT.md`. It does not activate services or certify
production RTO/RPO or distributed DR.

### r325 - Managed hourly storage observations

Optional `packsphere-storage-metering-worker` supports restart-safe bounded tenant
sampling, replay validation and dry-run. Deployment instructions and limitations:
`docs/STORAGE_METERING_SERVICE_EN.md`, `docs/STORAGE_METERING_SERVICE_IT.md`.
The observation is approximate, not an exact byte-hour integral.
