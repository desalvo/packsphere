## GitHub source import and PDF metadata verification — 2026-12-18

**Authoritative GitHub main:** complete source import commit `e2d196f5fe6529ff8ef59311c486e6689dc9d814` (782/782 expected exact Git blobs); 12 complete original PDF manuals committed in `9baaa2cce1231df6c0828aaed8da298ee0da1b83`; regenerated version-correct r326 PDFs in `0a9ee230bb3e6a0ad7ef93c2b19dcbdedda28da3`, GitHub Actions workflow 50345448054 **SUCCESS**, `scripts/build_manuals.py --check` passed.

**Product weighted planning estimate 44.2% (85.82/194)** unchanged; this is NOT RC readiness. CI quality runs 50343976483 and 50345448101 failed at Ruff; release metadata check passed, tests/packages/Docker skipped. r325 local full suite 1539 passed historically. r326 local full attempt before manual regeneration hit stale PDF r325 metadata (171 tests passed before first failure); after regeneration the manual builder check passed but no complete r326 suite is certified. B08–B13 and PostgreSQL/S3/HA/DR live gates remain open.

**Do not follow archived 'source import pending' statements below**. Read GitHub `HANDOFF.md`, `.handoff/state.json`, `docs/DEVELOPMENT_SNAPSHOT.json` and current CI before making changes.

---

## r326 — 18 dicembre 2026 — release-gate hardening e verifica import GitHub

**Prodotto complessivo: 44,2% stimato (85,82/194 punti), invariato.** Barra: [████░░░░░░]. Il ciclo di hardening r326 ha completato 3/3 interventi pianificati, ma non equivale a readiness RC.

### Software e regressioni

- `scripts/check_release.py` ora fallisce esplicitamente anche se eseguito con `python -O` (non usa `assert` come controllo di sicurezza).
- Controlla manifest `.yaml` e `.yml` anche in sottocartelle, includendo immagini `desalvo/packsphere` senza prefisso `ghcr.io`.
- Corretto `deploy/mirror-cronjob.yaml`, rimasto bloccato sull'immagine r301, e aggiornate tutte le immagini di esempio alla r326.
- Aggiunte regressioni r326 per release gate ottimizzato, manifest annidati, nomi immagine non qualificati e revisione malformata.

### Evidenze e limiti

- Suite completa **r325**, sorgenti prima dei cambiamenti r326: **1.539 test passati, 1 warning, nessun fallimento**, 176,17 secondi. Log `docs/validation/r326/full-suite-r325-baseline.log`. Non è suite completa r326.
- Release-gate r326: **9 test passati**, `python -O scripts/check_release.py` passato. Test mirati accounting/OCI della r325: 24 passati.
- ZIP storico r325 verificato: 40.004.041 byte, SHA-256 `247885cd29e0a59bade1fe628c2e4b938d18a79cf6058c71ed3454c8b9bf121b`, CRC valido.
- Ruff globale non eseguito (non disponibile localmente), test PostgreSQL/S3/HA/DR reali non eseguiti. B08–B13 rimangono aperte. RC non pronta.
- GitHub `desalvo/packsphere` main checkpoint `5e60206a0548ea8d3834ad7073e658c3334963a0` contiene UAHP ma non ancora sorgenti; il clone da questo workspace non funziona per errore DNS. Non dichiarare importazione completata.

### Handoff e priorità

GitHub è la sola fonte autorevole una volta importati i sorgenti. Questa copia r326 è una **candidate di recupero non ancora presente su GitHub**. Importare senza perdere i file `.handoff/`, validare esattamente il commit pubblicato, aggiornare stato e storico su GitHub, verificare CI e Ruff, poi chiudere per macroblocchi B08–B13. Non modificare la percentuale per controlli documentali.

**Commit cumulativo di importazione suggerito**, se nessun altro commit sorgente è stato dichiarato da r301: `feat: import PackSphere source, secure CI, harden deployment and quotas, add multi-protocol metering, OCI recovery, ledger reconciliation and release-gate checks`.

---

## r325 — 23 ottobre 2026 — stato corrente

**Prodotto: 44.2% stimato (85.82/194 punti), baseline ponderata v1.**
Barra prodotto: [████░░░░░░]. Ciclo: 100% del blocco locale B11 previsto.
È una stima di pianificazione sull’intero perimetro, non readiness di produzione.

### Nuovi sviluppi verificati

- Servizio di campionamento orario storage con pagine bounded e watermark tenant
  stabile: osservazione dell’ora UTC corrente, clock PostgreSQL condiviso dove disponibile.
- Replay che valida la coppia ledger/outbox già registrata: rifiuta dati mancanti,
  corrotti o attribuiti a tenant/metriche diversi; mantiene l’osservazione originaria.
- Ripresa dopo failure parziale senza doppio conteggio, dry-run e lock tenant prima
  della lettura del consumo. Worker con arresto ordinato, retry e fencing cooperativo opzionale.
- Profilo Compose metering, CronJob Kubernetes sospeso per default e unità systemd
  opzionale. Nessuna installazione o modifica eseguita su sistemi reali.
- CLI predefinita sull’ora corrente: nessun backfill inventato dopo downtime.
  Etichette storiche soltanto con --hour e --allow-historical-approximation espliciti.
- Istruzioni: docs/STORAGE_METERING_SERVICE_IT.md e docs/STORAGE_METERING_SERVICE_EN.md.

### Risultati e limiti

- 42 test locali mirati passati, 0 falliti; lint dei moduli modificati superato.
- 12 PDF rigenerati e controllati per metadati; 4 test manuali passati. Copertina
  amministratore IT verificata visivamente. Totale: 46 test selettivi passati.
- Metadati release e ingresso CLI installato verificati. Nessuna nuova dipendenza applicativa.
- Ruff globale: 1767 segnalazioni. La CI globale non è dichiarata verde.
- Suite completa non ripetuta: ultima evidenza integrale confermata resta r301
  (1471 passati, coverage 77.66%). Le verifiche selettive successive restano distinte.
- B11 passa da 0.55 a 0.80: +1.00 punto ponderato. Pesi e denominatore non cambiano.
- B08-B13 restano aperte nelle rispettive accettazioni complete: storage osservato
  puntualmente è approssimato, non un integrale esatto dei byte nel tempo. PostgreSQL/S3,
  deploy reali e HA/DR/fencing fisico non collaudati. RC NON PRONTA.

### Provenienza e continuità

Base effettivamente recuperata: r323. La chat menzionava r324 ma quel file non è
risultato recuperabile: nessun contenuto r324 viene dichiarato acquisito o fuso.
Questa r325 conserva il cumulativo r323 e aggiunge il blocco descritto sopra.
Inventari Cxx/Bxx, backlog, baseline, snapshot e storico rimangono inclusi.
Non effettuare commit/push/tag/release o interventi su server reali senza istruzione.

### Prossimo macroblocco

Consolidare attribuzione dei consumi e riconciliazione B08-B13; affrontare gate di
qualità e test infrastrutturali separatamente. Non aumentare la percentuale per
semplici helper o per collaudi non eseguiti. Non ripetere test già validi senza motivo.

---

## r323 — 2026-10-23 (latest)

- Fixed incomplete POSIX OCI quota/statistics accounting for nested repository paths. A shared, symlink-safe inventory now counts blobs below `**/blobs/sha256/<digest>` and excludes staging. Applied in API tenant admission, OCI quota checks and hourly storage metering.
- Tests: 11 selected tests passed (`docs/validation/r323/targeted-tests.log`). Python syntax validation and archive validation performed.
- B08 and B11 remain **OPEN**; real PostgreSQL concurrency, S3 backend, exact byte-hours and infrastructure validation are not demonstrated. B09, B10, B12, B13 and Ruff/RC gates also remain open.
- **Global estimate remains 43.7% (84.82/194 points)**: reliability fixes do not by themselves change the weighted functional baseline; RC not ready.
- Commit suggestion is cumulative since last explicitly declared commit (last declared assumption before r302); do not commit automatically.
- Next: exercise concurrent OCI + artifact quota paths on PostgreSQL, complete storage accounting reconciliation, full suite and Ruff.

## r321 — WebDAV download accounting and Range (2026-10-23)

- B10: WebDAV artifact and repository GET downloads now meter emitted bytes into ledger/outbox; HEAD and PROPFIND do not meter.
- Single HTTP byte ranges (`N-M`, `N-`, `-N`) supported with 206/416 and bounded streaming; 401 and malformed ranges do not create usage events.
- Cross-protocol selective regression: 9 passed, 0 failed. Python compile and static release check performed separately.
- B10 remains OPEN: mirror metering, network-level socket delivery/interruption validation and live integration remain missing.
- Global model v1 estimate **43.6%** (84.67/194), previous r320 **43.5%** (84.42/194). Planning estimate, not certification.
- Entire suite, Ruff, PostgreSQL/S3, Kubernetes/HA/DR have NOT been run here. RC NOT READY.
- Next: finish B08–B13, full CI checks and real-system qualification. Do not commit/push/tag/release without instruction.

# r320 — 2026-10-23 — PRE-RC (not ready)

**Product weighted completion:** 43.5% (84.42 / 194 planning points), up from r319 43.3%. **Cycle:** 2 coherent areas implemented locally; targeted verification 35 tests passed. No full suite, Ruff, PostgreSQL/S3 or live HA/DR tests were performed.

## Actual changes

1. B10: regular repository download and immutable generation snapshot now share bounded streaming and per-transfer `download_bytes` ledger/outbox metering; GET Range (`bytes=N-M`, `N-`, `-N`) returns 206; bad ranges 416; HEAD never meters. The counter is yielded bytes, NOT proof of client socket delivery. Public repository endpoints remain public.
2. Accounting hardening: manual ledger API rejects event keys >143 chars (150-char outbox key minus `ledger:` prefix), rejects mismatched metric units, and checks ledger/outbox consistency on idempotent retry instead of silently accepting missing/corrupted pair.
3. Updated Kubernetes and CronJob image references from r319 to r320, verified by `scripts/check_release.py`.
4. Added `tests/test_r320_repo_metering_ledger.py` and preserved all prior tests/history.

## Remaining blockers

B08 tenant/service principal ownership and PostgreSQL real concurrency; B09 OCI crash recovery and S3; B10 DAV, mirror endpoints, disconnect semantics and socket-level tests; B11 temporal integration; B12 publish transactional recovery; B13 physical cross-backend reconciliation. Ruff/CI, full regression suite, distribution builds, PostgreSQL/S3, HA/DR/fencing live acceptance still unverified. **Do NOT claim RC or closure**.

## Validation

`python -m pytest -q` with the selected accounting, OCI, download, ledger and repository test modules: **35 passed**. Syntax compileall passed. Inspect `docs/validation/r320/targeted-tests.log` for exact modules and output.

## Continue automatically

Read `docs/HANDOFF_STANDALONE.md`, `docs/DEVELOPMENT_SNAPSHOT.json`, this document, inventory, backlog and baseline. Preserve cumulative history and existing IDs. No commit/push/tag/release/live servers without explicit user approval. Suggested one-line English commit must summarize all modifications since the last explicitly declared commit (last declared commit not yet verified past r301).

---

# r319 — 2026-10-22 — PRE-RC; B08–B10 STILL OPEN

**Product completion: 43.3% estimate (84.02/194 planning points).** Cycle: 2/2 targeted work packages verified locally.

- **B10 partial:** OCI blob GET/HEAD supports a single byte range (`N-M`, `N-`, `-N`), HTTP 206/416, `Content-Range`, `Accept-Ranges`, accurate `Content-Length`; only emitted GET byte chunks enter the ledger, HEAD has no charge. Retains authentication and SHA-256 integrity verification. Not proof of remote socket delivery; DAV/repository and interruption semantics remain open.
- **B37 partial:** fixed distributed Kubernetes manifests and reservation cronjobs containing stale r301 image tags; `scripts/check_release.py` now passes. Live cluster installation still untested.
- **Verification:** 55 selected tests passed (OCI, reservations and Range regressions). Python compileall and release metadata check passed. Full suite/Ruff/live PostgreSQL/S3/DR/HA NOT run. B08, B09 and B10 must not be marked closed.
- **Handoff:** consult `docs/HANDOFF_STANDALONE.md`, this status, `docs/DEVELOPMENT_SNAPSHOT.json`, inventory, backlog and weighted baseline. No commit/push/tag/release/server changes executed.

---

# r318 — 2026-10-22 — PRE-RC, B08–B10 NOT CLOSED

**Product estimate: 43.1% (83.62 / 194 weighted points)**, model v1. This is a subjective, reproducible planning estimate, not certified readiness. **Cycle: 1 targeted functional block validated.**

- **B10 partial:** GET `/files/{slug}/{name}` handles RFC-style single `bytes` range forms (`N-M`, `N-`, `-N`) with 206, `Content-Range` and exact `Content-Length`; rejected unsupported or unsatisfiable ranges return 416. `HEAD` uses the same authorization and returns headers without emitting billable transfer data. Metering counts the chunks yielded by the API for the selected slice. No claim of proven socket delivery.
- **Tests:** 8 passed including new regression `tests/test_r318_file_ranges.py` (Range, suffix/open ranges, HEAD, 416, private access and ledger quantities), core and OCI download regressions. One pre-existing short JWT test-key warning. Python syntax verification passed. Full suite and Ruff **not rerun**.
- **B08 still open:** CI/OCI upload ownership and real PostgreSQL cross-tenant concurrent admission. **B09 still open:** crash recovery, scheduled reconciliation, S3 and PostgreSQL validation. **B10 still open:** DAV, repository, OCI Range, interrupted socket semantics and production integration. These cannot be declared fully closed.
- **Release candidate:** NOT READY. PostgreSQL, S3, CI/Ruff, full suite, deployment and DR/HA/fencing gates remain unverified.
- **Next tasks:** close B08 ownership with explicit service-principal semantics and schema migrations; B09 durable recovery and backend matrix; B10 multi-protocol byte accounting and disconnect tests; run full suite and Ruff; retain Cxx/Bxx IDs and cumulative histories.
- **Commit policy:** one-line English message covering changes since the last explicitly declared commit; no commit/push/tag/release or real-server actions without permission.

---

# r317 — 2026-10-22 — PRE-RC, NOT RELEASE CANDIDATE

**Prodotto: 42.9% stimato (83.32/194 punti)**; modello globale v1. **Ciclo r317: 1/1 blocco verificato**, B10 resta aperto.

- **B10:** download OCI `GET /v2/{slug}/{project}/blobs/{digest}` con eventi ledger/outbox `download_bytes` per ogni trasferimento; `HEAD` non genera addebiti. Preservati controllo digest e autorizzazione del router OCI. 9 test mirati OCI superati, inclusa regressione doppio GET / HEAD.
- **Limiti B10:** il numero di byte `yield` non prova ricezione socket; disconnessioni e invio asincrono, Range, DAV e download repository necessitano integrazione/test ulteriori. Non dichiarare B10 chiusa.
- **B08–B13:** ancora parziali, come elencato nel backlog. Ruff, suite completa, PostgreSQL, S3, Docker/Podman/Kubernetes, fencing e DR/HA reali non verificati in r317. **NON promuovere a RC.**
- **Handoff:** leggere `docs/HANDOFF_STANDALONE.md`, `docs/DEVELOPMENT_SNAPSHOT.json`, inventari, backlog, baseline e log r317. Conservare ID Cxx/Bxx e storico.
- Nessun commit, push, tag, release o modifica a server. Commit suggerito cumulativo dall'ultimo dichiarato, ipotesi r301: `feat: secure CI, harden deployment and quotas, add OCI/file upload and download metering, ledger recovery, reconciliation and standalone tracking`.

---

# Ciclo r315 — 2026-10-22 — NON RELEASE CANDIDATE

**Prodotto: 42.8% stimato (83.02/194), modello v1.** Ciclo: 1/1 blocco funzionale completato localmente.

- B09: nuova CLI `packsphere-oci-metering-reconcile`, scan bounded di intent journal OCI preparati/stored/committed, verifica dimensione/digest e path POSIX senza symlink, dry-run default; `--apply` ripristina ledger+outbox nella stessa transazione, senza duplicare metriche già registrate. Non elimina file.
- **Limiti:** recovery on-demand, non rende atomica la pubblicazione; repository con chiavi metering oltre 143 caratteri sono segnalati, non addebitati; S3 e concorrenza PostgreSQL non verificati. La ricerca verifica solo blob con intent persistente, non tutti i blob fisici.
- Test: 10 mirati passati. Full-suite, Ruff e collaudi PostgreSQL/S3/HA/DR non eseguiti. Gate RC NON superati: non etichettare release candidate, non fare tag o release.
- Commit suggerito deve coprire cumulativamente r302–r315 se nessun commit dichiarato dall'utente.

---

# Ciclo r314 — 2026-10-22

**Prodotto:** 42.6% stimato (82.72/194 punti; +0,65 punti ponderati). **Ciclo:** 3/3 interventi previsti, test superati; B09 non chiusa.

- **B09:** metering automatico OCI per upload monolitico e resumable, con identità tenant/progetto/digest e ledger/outbox idempotenti; retry e blob esistenti non sono addebitati due volte. Registra solo digest verificato e upload pubblicato.
- **Regressioni:** 15/15 test selettivi su OCI, CI/file upload e quota/journal OCI; mismatch digest non genera accounting.
- **Limite critico:** il commit contabile avviene dopo la pubblicazione su POSIX: arresto del processo o DB non disponibile può lasciare il blob senza ledger. B09 rimane aperta e richiede riconciliazione/recovery, DB PostgreSQL reale, S3 e validazione infrastrutturale.
- Nessuna full-suite, Ruff, CI, HA/DR o prove su server reali effettuate in questo ciclo. La baseline completa storica resta r301: 1471 test, coverage 77,66%, 1700 segnalazioni Ruff.
- Continuazione: snapshot/backlog/baseline/log r314 sono autorevoli rispetto alle intestazioni storiche non aggiornate nei documenti cumulativi. Commit monoriga inglese cumulativo dall'ultimo dichiarato (non verificato oltre r301). Nessun commit/push/tag/release.

---

# Sviluppo corrente r309 — 2026-10-22

Avanzamento globale (stima pesata v1): **42.1%** (81.66/194 punti). Non certificazione di produzione.
Avanzamento ciclo r309: **100% degli interventi pianificati (3/3)**.

- B13: audit read-only ora identifica ledger con unità sconosciute/discordanti, quantità negative o non valide, e outbox in dead-letter. Gli errori possono coesistere con coppie ledger/outbox apparentemente presenti.
- Accounting: limitata la chiave ledger a 143 caratteri per rispettare `ledger:` + chiave nel campo outbox VARCHAR(150) di PostgreSQL; validato il tenant ID.
- Test: 13/13 mirati superati, inclusi 2 test nuovi. Suite completa, Ruff e PostgreSQL reale NON eseguiti in r309.
- Residui: B08–B13 (inclusa riconciliazione fisica), B35, integrazione Docker/PostgreSQL/S3, HA/DR reale. Nessuna chiusura artificiale.
- Continuità: leggere `docs/HANDOFF_STANDALONE.md`, `docs/DEVELOPMENT_SNAPSHOT.json`, JSON baseline e backlog. Conservati storico precedente e identificatori Cxx/Bxx.
- Nessun commit/push/tag/release né intervento server. Commit inglese cumulativo dall'ultimo dichiarato (ipotizzato precedente r302).

---

# PackSphere — Development status cumulativo

# Ciclo r308 — handoff standalone e riconciliazione usage (22 ottobre 2026)

**Prodotto:** [████████░░░░░░░░░░░░] **42,1% stimato (81,60/194)**; baseline globale v1 pesata, +0,1 pp da r307. **Ciclo r308:** [██████████] **100% (3/3 obiettivi locali: audit/CLI, guard storage, handoff e regressioni)**. Non è il 100% delle macroaree.

- **B13 parziale:** nuovo audit read-only `packsphere/usage_reconcile.py` e CLI `packsphere-usage-reconcile`; verifica presenza di coppie ledger/outbox per tenant, payload corretti, eventi orfani e mancanze, exit code !=0 su anomalie. Non corregge automaticamente dati, non prova la completezza dei consumi fisici; S3 e riconciliazione end-to-end ancora aperti.
- **B11 parziale:** rifiuto di timestamp nel futuro al campionatore storage; campionamento orario ancora approssimativo e da schedulare.
- **Persistenza autosufficiente:** `docs/HANDOFF_STANDALONE.md`, `docs/DEVELOPMENT_SNAPSHOT.json`, `docs/validation/r308/targeted-tests.log`; descrivono stato, regole, baseline, verifiche, storicità e priorità leggibili senza chat precedenti.
- **Test r308:** 21 mirati passati sui cicli r302-r308; non è full-suite. Baseline integrale r301: 1471 passati, 77,66% coverage; CI Ruff 1700 segnalazioni storiche; nessun nuovo collaudo live DR/HA.
- **Prossime priorità:** B08 quota ownership; B09 OCI; B10 protocolli/Range/interruzioni; B11 calcolo temporale e S3; B12 crash gap; B13 riconciliazione fisica. In parallelo B35 Ruff, prove PostgreSQL/Compose, audit/fencing.
- **Commit:** nessuno eseguito; suggerimento monoriga inglese cumulativo dall'ultimo commit dichiarato (ultimo riferimento disponibile precedente a r302).


Aggiornamento software: **22 ottobre 2026**. Software: **0.1.0-r307**.
La baseline verificata della r301 resta conservata nello storico sottostante; i risultati r302 non sostituiscono una full-suite nuova.

## Ciclo r307 — metering storage e statistiche ledger (22 ottobre 2026)

**Barra del prodotto:** [████████░░░░░░░░░░░░] **42,0% stimato** (81,45/194, modello pesato v1; r306 40,7%, +1,3 pp). **Barra del ciclo pianificato:** [██████████] **100% (3/3: sampler/CLI, API statistiche, regressioni+documentazione)**. Le barre NON indicano produzione-ready.

- **B11 parziale:** nuovo `packsphere/storage_metering.py` e CLI `packsphere-storage-metering` per snapshot per tenant ogni ora UTC (metrica `storage_byte_hours`), conteggio artifact e blob OCI POSIX, chiave `storage-hour:<tenant>:<YYYYMMDDHH>` stabile, ledger e outbox nello stesso commit, ripresa tenant-per-tenant dopo crash, replay senza doppio conteggio anche se lo storage cambia. Esecuzione da schedulare esternamente (una volta ogni ora). Non garantisce media temporale esatta dell'ora; richiede scheduler live, cronologia dei delta e test PostgreSQL/S3 prima di chiudere B11.
- **B13 parziale:** endpoint `GET /api/tenants/{slug}/usage` include `ledger_totals` per metriche contabilizzate senza sostituire il contatore fisico `storage_bytes`; non equivale a riconciliazione automatica tra provider.
- **Verifiche:** 11 test selettivi passati (nuovi r307 + regressioni r304/r306), compileall e verifica ZIP. Nessuna full-suite r307 né nuovo risultato Ruff: baseline integrale r301 1471 test / 77,66% coverage / 1700 segnalazioni Ruff.
- **Ancora mancanti:** B08–B10, completamento B11-B13, B14–B18, B19+, packaging e collaudi reali (DR/HA non chiusi). Il modello globalmente stimato conserva 24 Cxx e 41 Bxx e pesi fissi; ricalcolo documentato nel JSON.
- **Commit:** non eseguito, messaggio suggerito deve essere cumulativo dall'ultimo commit dichiarato dall'utente, non solo r307.

## Ciclo r306 — metering publish repository e download mirror GUI (22 ottobre 2026)

**Avanzamento prodotto stimato 40.7%**, baseline pesata v1 mantenuta (punti 78.95/194), non una certificazione produttiva. **Barra prodotto:** [████████░░░░░░░░░░░░] 40.7%. **Ciclo mirato:** 2/2 modifiche codificate, non significa 100% delle macroaree B12/B31.

- **B31 (parziale):** download report mirror dalla GUI ora usa `fetch` con Bearer token, controllo di HTTP status, Blob, filename esplicito e revoca object URL; il link con navigazione non autenticata è rimosso. Endpoint confermato via TestClient (401 anonimo, 200 autorizzato e redazione dettagli). Mancano test browser end-to-end.
- **B12 (parziale):** publish CI e tenant generano un ledger `publish_jobs=1` e outbox tramite idempotency key `repository-publish:<tenant>:<generation>` dopo successo della pubblicazione. Pubblicazioni fallite non chiamano il metering. **Resta un crash gap tra aggiornamento del puntatore repository e commit del ledger**; la contabilizzazione deve diventare recuperabile e riconciliabile prima della chiusura B12. Non conteggiati altri tipi di publish.
- **Test mirati:** 12 passati (`tests/test_r306_mirror_publish_metering.py`, test r76 e r304); `compileall` e `node --check` riusciti. Una suite completa è stata avviata ma è scaduta per timeout dell'ambiente: non dichiararla superata. Baseline integrale storica r301 = 1471 passed, coverage 77,66%; Ruff 1700 storico non risolto.
- **Prossime priorità:** B08–B11, completezza B12, accounting OCI, integrazione DB reale, lint B35, audit/fencing B14–B18 e collaudi. DR/HA non chiusi.
- **Commit:** nessun commit effettuato; riassumere tutte le modifiche dall'ultimo commit dichiarato, presumibilmente prima di r302 se non comunicato diversamente.

## Baseline prodotto v1 — valutazione documentale dopo r305 (22 ottobre 2026)

**Avanzamento globale stimato: 39.8%** · `[████████░░░░░░░░░░░░]` · intervallo di sensibilità 32.1–47.4%. Non è una percentuale certificata del prodotto. Documenti: `docs/PRODUCT_COMPLETION_BASELINE_V1_IT.md` e `docs/PRODUCT_COMPLETION_BASELINE_V1.json`. Il nuovo modello include tutte le 24 Cxx e le 41 Bxx con pesi espliciti, riconoscendo verifica solo locale e incompletezza infrastrutturale. **La revisione software rimane r305.** Non è stata effettuata alcuna modifica al codice né eseguita nuova suite; il riferimento integrale resta r301. Per mantenere la confrontabilità, aggiornare punteggi e prove nel modello prima di pubblicare una nuova percentuale.

## Ciclo r305 — download byte metering (22 ottobre 2026)

**Barra ciclo: [██████████] 100% (3/3: streaming file, regressioni autorizzazione/metering, inventari). Avanzamento complessivo prodotto: N/D**, non stimabile finché non si dispone di baseline comparabile. La percentuale NON rappresenta l’intero prodotto.

- **B10 (parziale):** download file `/files/{slug}/{name}` ora contabilizza i byte ceduti dall'iteratore streaming tramite evento ledger/outbox con chiave unica per trasferimento; niente evento per flusso vuoto o download negato. Non viene contabilizzata automaticamente la dimensione nominale prima dello streaming. Una sessione separata registra gli eventi al termine del generatore, senza bloccare in anticipo il download.
- **Limitazioni importanti:** i byte ceduti all'iteratore non certificano il recapito al client; interruzioni e finalizzazione ASGI richiedono test reali; eventuali errori del DB dopo lo streaming non consentono rollback dell'HTTP già avviato. DAV, OCI, repository, HTTP Range e HEAD non coperti. Pertanto **B10 resta aperto**.
- **Test:** `tests/test_r304_upload_metering.py`: 5 passati, incluse 2 regressioni nuove; suite selettiva estesa: 14 passati, 1 warning JWT preesistente. `compileall` riuscito. Non effettuati test integrali o collaudi infrastrutturali.
- **Baseline integrale storica r301:** 1471 passati, 77,66% coverage, 1700 Ruff. Non attribuire tali valori alla r305.
- **Prossimi passi:** contabilizzazione degli altri protocolli e disconnessione/Range/HEAD B10; quote B08; OCI B09; storage byte-hours B11; publish B12; riconciliazione B13 e full suite/CI.
- **Commit:** nessun commit effettuato; la proposta va calcolata dall'ultimo commit dichiarato, includendo tutti i cicli non ancora committati.

## Ciclo r304 — accounting transazionale upload (22 ottobre 2026)

**Barra ciclo: [██████████] 100% (3/3 interventi definiti per questa tranche: metering CI, metering upload file, regressioni). Avanzamento complessivo prodotto: N/D**. Il perimetro delle feature non è ancora scomposto in unità omogenee e verificabili. Le 24 Cxx e le 41 Bxx non costituiscono un denominatore valido; non si assegna una percentuale arbitraria.

- **B09 (parziale):** nuovo `packsphere/usage_metering.py`, inserimento transazionale di `LedgerEvent` e `OutboxEvent` per upload file e upload CI, chiave deterministica `artifact-upload:<id>`; un duplicato idempotente equivalente non genera nuovi eventi, un conflitto è respinto. Gli upload respinti non creano ledger. Persistono la traccia `Usage` originale e le verifiche scope CI B01.
- **B09 non chiuso:** upload OCI, riconciliazione storage-vs-DB in crash window, prove su PostgreSQL concorrente e integrazione dei restanti protocolli. **B08, B10, B11, B12** ancora aperti. Non equiparare incremento del ledger con addebito commerciale reale.
- **Metadati:** `_build_revision.py`, `REVISION` sorgente e package aggiornati a r304 (la r303 conteneva metadati wheel ancora r302).
- **Test:** 24 test selettivi passati, 1 warning preesistente su JWT con chiave corta in test; include tre nuovi test HTTP r304 e verifica programmatica di ledger/outbox. Nessuna nuova suite integrale, coverage, CI Ruff, installazione o prova live: resta baseline r301 1471 passati / 77,66% coverage / 1700 segnalazioni Ruff.
- **Prossimi passi:** completare metering OCI e riconciliazione B09; B08 quote/ownership, B10 streaming, B11 byte-hours, B12 publish jobs; verificare concorrenza PostgreSQL e avviare percorso misurazione percentuale globale con unità di accettazione omogenee.

## Ciclo r303 — contratti e deployment (22 ottobre 2026)

**Barra di avanzamento ciclo: [██████████] 100% (3/3 interventi codificati e testati); percentuale globale prodotto: N/D**, poiché il denominatore funzionale omogeneo non è ancora validato. Le 24 Cxx e le 41 Bxx non sono unità comparabili: calcolarne il rapporto sarebbe fuorviante.

- **B28 (parziale):** schema SQLAlchemy GlobalJob `kind VARCHAR(80)` e `payload VARCHAR(65536)` coerenti con il validatore; nuova migrazione incrementale `0010_global_jobs_payload_contract.sql` per database già avviati. Regressione sui confini e UTF-8 eseguita su SQLite. **Mancano:** applicazione migrazione su PostgreSQL reale e test concorrenti PostgreSQL.
- **B37 (parziale):** URL pubblico HTTPS di default dal nome host nel wizard; validazione dell'URL e rifiuto di HTTP remoto; variabile `PACKSPHERE_PUBLIC_BASE_URL` propagata al `.env` generato, al servizio API Compose e al Secret Kubernetes del wizard. **Mancano:** TLS/ingress reali, client OCI esterno con challenge/login/pull, verifica degli ambienti già distribuiti.
- **B13 (parziale):** l'endpoint `/api/tenants/{slug}/usage` usa il medesimo conteggio dei blob OCI POSIX delle quote, includendo `Artifact` e blob OCI SHA-256 (non file non validi). Regressione su 7 B di artifact e 768 B di OCI. **Mancano:** riconciliazione billing ledger e backend S3/architetture alternate (B09–B11).

**Verifiche r303:** 13 test mirati passati, 1 warning legacy JWT; `compileall` senza errori. Nessuna full-suite r303, nessuna verifica CI, Docker/Podman o PostgreSQL remoto. **CI Ruff**: baseline storica 1.700 segnalazioni r301, non sanata. La baseline suite complessiva resta 1.471 passati, coverage 77,66% alla r301, e **non** va attribuita alla r303.

**Ancora mancanti prioritari:** B08–B12 (quota per utente e accounting transazionale), collaudi infrastrutturali B02–B04/B28/B37, B14–B18 audit/fencing/DR/HA, Ruff B35 e tutte le Bxx residue secondo backlog. Non dichiarare chiusi DR/HA o comportamenti end-to-end senza test reali.

**Prossimi passi:** introdurre accounting idempotente e integrato nel write path, mantenendo coerenza ledger/outbox e validazione dei download parziali; consolidare checklist funzioni a unità comparabili per percentuale globale; ripetere suite completa e lint; validare in ambiente isolato PostgreSQL e client OCI.

## Ciclo r302 — modifiche, verifiche e residui (22 ottobre 2026)

**Avanzamento del ciclo mirato: 7/7 interventi di prima tranche effettuati (100% delle modifiche pianificate); nessuna percentuale globale del prodotto.**

- **B01 (P0):** blocco upload CI con credenziale `read` (HTTP 403), `upload` e `publish` autorizzate; test di regressione e verifica publish negato agli scope non autorizzati. Correzione nel controllo server, non solo interfaccia.
- **B02:** spostato `mirror` da `volumes` a `services` nel Compose, profilo `mirror` preservato. YAML validato con parser; Docker/Podman Compose non disponibili nell'ambiente.
- **B03:** aggiunti pacchetti container per strumenti di repository APT/RPM, GPG, rsync e SSH. Immagine da costruire e testare realmente su entrambe le piattaforme.
- **B04:** payload fpm comprende `usr` e `opt` per includere il virtualenv. Installazione DEB/RPM pulita ancora da collaudare.
- **B05:** metadati `VERSION`/`REVISION` importati dal modulo interno al wheel; wheel costruito e metadati r302 ispezionati. Da provare installazione nel sistema target.
- **B06:** limite OCI dinamico letto dalle impostazioni persistenti a ogni richiesta e chunk; regressione HTTP 413 su upload monolitico e resumable dopo modifica amministrativa.
- **B07:** il valore SQL NULL dei tenant senza quota non viene più convertito nel default 5 GiB; verificati bootstrap e creazione amministrativa.

**Test nuovi:** `tests/test_r302_security_deployment.py` (4 passati). **Suite ampliata eseguita:** 29 passati, un warning JWT legacy; non è la suite globale. **Wheel:** build senza isolamento riuscita; `_build_revision.py` presente. **Verifica YAML:** struttura valida in PyYAML. Il valore r301 di 1.471 test/77,66% rimane storico, non risultato r302. **Lint Ruff:** debito storico di 1.700 segnalazioni alla r301, non dichiarato risolto.

**Ancora mancante/bloccato:** verifica reale Docker/Podman Compose, build e installazione di immagini e DEB/RPM, matrice degli strumenti eseguibili, prova GitHub CI; B08–B13 accounting/quote, B28 contratto DB PostgreSQL, B37 realm OCI, B14–B18 audit/fencing/DR/HA e tutte le altre voci Bxx restano aperte. Per B03/B04 la modifica è solo statica e NON chiude il criterio di accettazione completo; B02 idem fino a validazione Compose nativa. Nessun collaudo su PostgreSQL/S3/cluster reali, né rilascio.

**Prossimi passi:** finalizzare B28/B37, prove container/packaging, poi B08–B13 e riconciliazioni contabili transazionali; infine audit/fencing e drill reali. Consolidare requisiti funzionali a granularità omogenea prima di attribuire percentuale di avanzamento globale.

## Come riprendere lo sviluppo

Questo file è il punto di ingresso dello stato di sviluppo. Include capacità
presenti, lavoro residuo, verifiche, limiti, priorità e storico. Aggiornarlo a ogni
nuovo ciclo; conservare gli ID Cxx/Bxx e registrare le nuove prove e le regressioni.

File di supporto inclusi nel package:
- `docs/DEVELOPMENT_INVENTORY.json`: inventario delle capacità C01-C24.
- `docs/DEVELOPMENT_BACKLOG.json`: tutte le 41 voci B01-B41, evidenze e criteri di chiusura.
- `docs/DEVELOPMENT_AUDIT_R301_IT.md`: analisi funzionale completa della r301.
- `docs/validation/r301/full-suite-audit.log`: esecuzione integrale con coverage.

## Quadro corrente e avanzamento

- **24 capacità presenti e verificate localmente**, con i limiti elencati sotto.
- **41 voci residue**: 28 core, 5 infrastrutturali, 5 estensioni, 2 commerciali e 1 di release.
- Le voci residue includono bug, sviluppo incompleto, collaudi e decisioni di perimetro: non sono 41 bug.
- **Percentuale complessiva del prodotto: N/D.** Gli inventari hanno granularità
  diversa; non usare 24/(24+41), percentuale test o numero revisioni come sviluppo globale.
- Per una percentuale globale servono requisiti a granularità comparabile e pesi
  espliciti. Le barre del singolo ciclo devono essere etichettate come tali.

## Inventario delle capacità implementate

Stato comune: **implementata e verificata localmente entro i limiti indicati**.
Non significa che l’intera macroarea sia completa o validata in produzione.
I percorsi del codice sono relativi a `packsphere/`; i test a `tests/`.

| ID | Capacità presente | Evidenza | Limiti e attività collegate |
| --- | --- | --- | --- |
| C01 | Login locale, hash password Argon2 e JWT con scadenza | `security.py; app.py`; `test_core.py` | Non include SSO generico, revoca anticipata delle sessioni o intero lifecycle utenti; B41. |
| C02 | Creazione utenti/tenant, aggiunta membership e cambio password | `app.py`; `test_core.py; test_credentials.py` | Non chiude gestione utenti/tenant; quota illimitata e lifecycle aperti B07/B22/B41. |
| C03 | Generazione, scadenza e revoca delle credenziali API e DAV | `app.py; webdav.py`; `test_credentials.py` | Il controllo read sulle scritture CI resta difettoso: B01. Non dichiarare completata tutta l’autorizzazione. |
| C04 | Verifica locale delle regole di trust GitHub Actions OIDC | `github_oidc.py`; `test_github_oidc.py` | Trust e token verificati nei test; integrazione live con GitHub da collaudare. |
| C05 | Upload file con staging, SHA-256 e limite dimensionale | `app.py`; `test_core.py; test_limits_queue.py` | Non chiude limite runtime OCI, metering o permessi CI: B01/B06/B09. |
| C06 | Download file pubblico/privato con autorizzazione tenant | `app.py`; `test_core.py` | Metering dei byte trasferiti non implementato: B10. |
| C07 | Backend per file generici POSIX e S3 con controlli integrità | `storage.py`; `test_storage_backends.py` | S3 testato tramite contratti locali; provider reale non collaudato. OCI/repository restano POSIX: B19. |
| C08 | Reservation persistenti, transizioni e pulizia delle scadenze | `reservations.py; reservation_worker.py`; `test_reservations.py; test_reservation_worker.py` | Quote cross-protocollo/utente da completare B08; validazione concorrenza reale separata. |
| C09 | Generazioni APT/RPM, pubblicazione, firme/verifiche e rollback | `repositories.py`; `test_repository_signing.py; test_repository_manifest_hardening.py` | Primitive testate localmente; tool nel container, fencing rollback e client APT/DNF reali ancora aperti B03/B15/B36. |
| C10 | Ispezione dei keyring e pianificazione rotazione firmatari | `trust_check.py; signer_rotation.py`; `Suite globale r301 e moduli dedicati` | Non distribuisce chiavi private né certifica il ciclo operativo di firma. |
| C11 | Sottoinsieme OCI: push/pull, resumable, manifest/index e tag | `oci.py`; `test_oci.py` | Non è conformità OCI completa: limiti runtime, GC e interoperabilità B06/B20/B21. |
| C12 | Visibilità repository OCI e token con scope repository | `oci.py; app.py`; `test_oci.py` | Policy pubblica/privata testata; non chiude bug delle credenziali CI B01 né configurazione realm B37. |
| C13 | Verifica dei layout OCI e import entro i limiti dichiarati | `oci_layout_verify.py; oci_mirror_import.py`; `test_oci_mirror_import.py` | Blob limitati a 128 MiB; negoziazione auth e grandi layer sono B25/B26. |
| C14 | Primitive mirroring multiprotocollo, snapshot, retention e diagnostica | `mirror.py; mirror_job_reports.py; mirror_reconcile.py`; `test_mirror.py; test_mirror_incremental.py; test_mirror_reconcile_r89.py` | Suite locale; Compose, eseguibili esterni e collaudi live aperti B02/B03/B36. |
| C15 | Coda persistente: lease, heartbeat, retry e recupero job scaduti | `jobqueue.py; queue_worker.py`; `test_job_fencing.py; test_job_recovery.py` | Contratto payload PostgreSQL e concorrenza globale B28/B29; HA non certificata B18. |
| C16 | Ledger idempotente e outbox con retry/dead-letter/revisione | `outbox.py; outbox_cli.py; app.py`; `test_ledger.py; test_outbox.py; test_outbox_retries.py` | L’ingestione automatica dei consumi è incompleta B09-B12; il dispatcher predefinito valida il ledger, non integra un provider pagamenti. |
| C17 | Preventivi, bozze e approvazioni amministrative non fiscali | `billing.py; invoice_drafts.py; billing_review.py`; `test_billing.py; test_billing_review.py; test_billing_draft_store.py` | Non crea abbonamenti, addebiti o fatture fiscali B39/B40. |
| C18 | Ricevute manuali, portfolio, closeout, export e verifiche | `billing_receipts.py; billing_portfolio.py; billing_closeout.py`; `test_billing_receipts.py; test_billing_portfolio.py; test_billing_closeout_r160.py` | Evidenze amministrative; nessuna conferma di incasso bancario o documento fiscale B39/B40. |
| C19 | Registro audit persistente con ricerca, paginazione, export e retention | `audit.py; audit_cli.py; audit_evidence.py`; `test_audit.py; test_r236_audit_bundle.py` | Non chiude copertura transazionale globale e mutazioni OCI/worker B14. |
| C20 | Backup DB, verifica integrità e primitive replica autenticata | `backups.py; postgres_online_backup.py; backup_worker.py`; `test_backups.py; test_r156_postgres_online_backup.py; test_r276_backup_publication_durability.py` | Backup database non è backup dell’intero sistema; prove provider/PG reali e DR separati B17. |
| C21 | Bundle offline DB/POSIX e strumenti per segreti cifrati | `offline_bundle.py; artifact_snapshot.py`; `test_offline_bundle.py; test_artifact_snapshot.py` | Freeze esterno necessario; nessuna attivazione automatica segreti/Kubernetes B16/B17. |
| C22 | Strumenti S3 export/verifica/restore e configurazione bucket | `s3_recovery.py; s3_bucket_configuration.py`; `Suite globale r301; test dedicati S3 con client simulati` | Contratti verificati localmente; restore e coerenza distribuita reali aperti B17. |
| C23 | Recovery in staging, checkpoint e controlli di readiness | `recovery_run.py; recovery_readiness.py; recovery_pg_evidence.py`; `test_recovery_run_r97.py; test_recovery_run_r98.py; test_r300_postgres_recovery_driver.py` | Non attiva il server e non garantisce atomicità PostgreSQL/POSIX/S3 B17. |
| C24 | Benchmark offline: durata monotona, budget, HMAC e storico | `recovery_benchmark.py`; `test_r301_recovery_benchmark.py: 30 test, coverage 92.51%` | Misura solo il rehearsal locale, non RPO/RTO di produzione B17. |

## Attività ancora aperte

Le condizioni di chiusura e le evidenze dettagliate sono conservate nel JSON
allegato; questa tabella ne rende visibile l’intero elenco anche qui.

| ID | Priorità | Perimetro | Attività | Stato alla r301 |
| --- | --- | --- | --- | --- |
| B01 | P0 | core | Scope delle credenziali CI | Corretto; regressioni locali passate r302 |
| B02 | P1 | core | Compose e servizio mirror | Struttura corretta; Compose CLI da provare |
| B03 | P1 | core | Prerequisiti immagine container | Dipendenze aggiunte; build da provare |
| B04 | P1 | core | Pacchetti DEB/RPM funzionanti | Payload corretto; installazione da provare |
| B05 | P1 | core | Metadati release nel wheel | Wheel r302 verificato |
| B06 | P1 | core | Limite upload dinamico OCI | Regressioni locali passate r302 |
| B07 | P1 | core | Tenant con quota illimitata | Regressioni locali passate r302 |
| B08 | P1 | core | Quote utente coerenti fra protocolli e tenant | Parziale, concorrenza da provare |
| B09 | P1 | core | Metering automatico degli upload | Difetto riprodotto |
| B10 | P1 | core | Metering automatico dei download | Non implementato nel flusso |
| B11 | P1 | core | Campionamento storage byte-hours | Non implementato nel flusso |
| B12 | P1 | core | Metering automatico publish_jobs | Non implementato nel flusso |
| B13 | P1 | core | Statistiche e contabilizzazione storage unificate | Difetto riprodotto |
| B14 | P1 | core | Audit globale delle operazioni | Parziale |
| B15 | P1 | core | Copertura completa del writer fencing cooperativo | Parziale |
| B16 | P1 | infrastructure | Fencing fisico dei writer esterni | Non realizzato dal software |
| B17 | P1 | infrastructure | Drill DR distribuito completo | Da collaudare e integrare |
| B18 | P1 | infrastructure | HA e failover multinodo | Da collaudare e integrare |
| B19 | P3 | extension | Storage S3-native per repository e OCI | Limite architetturale dichiarato |
| B20 | P2 | infrastructure | Conformità e interoperabilità OCI | Sottoinsieme implementato |
| B21 | P2 | core | Lifecycle OCI e garbage collection | Non implementato come ciclo completo |
| B22 | P2 | core | Lifecycle dei file e dei tenant | Parziale |
| B23 | P3 | extension | Mount virtuali OCI | Non presenti |
| B24 | P3 | extension | Gateway SFTP | Non presente |
| B25 | P2 | extension | Negoziazione autenticazione OCI remota | Limitata al token fornito |
| B26 | P2 | extension | Replica OCI con blob oltre 128 MiB | Limite dichiarato, perimetro incoerente |
| B27 | P1 | core | Migrazioni DB gestite | Parziale |
| B28 | P1 | core | Contratto coda e schema PostgreSQL | Disallineamento statico confermato |
| B29 | P2 | core | Concorrenza globale delle operazioni costose | Parziale |
| B30 | P2 | core | Completezza della GUI operativa | Parziale |
| B31 | P2 | core | Download report mirror dalla GUI | Difetto riprodotto nel contratto HTTP |
| B32 | P2 | core | Traduzione completa IT/EN | Parziale |
| B33 | P2 | core | Readiness e osservabilità operativa | Parziale |
| B34 | P1 | core | Documentazione e manuali completi | Difetto statico confermato |
| B35 | P1 | core | Lint globale e controlli statici | Gate CI fallito |
| B36 | P1 | infrastructure | Validazione release e piattaforme | Da completare |
| B37 | P1 | core | URL pubblico e challenge OCI nel deployment | Configurazione incompleta |
| B38 | P2 | release | Materiale della release | Aperto esplicito |
| B39 | P1 | commercial | Abbonamenti e pagamenti effettivi | Non implementati |
| B40 | P1 | commercial | Emissione di documenti fiscali | Non implementata |
| B41 | P2 | core | Lifecycle utenti e membership | Parziale |

## Ultima verifica integrale

- **1471 test passati, 0 falliti, 2 warning**; durata 878.61 s.
- Coverage aggregato linee/rami **77.66%**, soglia 70% superata.
- Ruff globale: **1700 segnalazioni**; la CI complessiva resta bloccata sul lint.
- Build wheel riuscita; import isolato mostra il difetto B05 (r1 anziché r301).
- Sonde locali confermano scope read scrivibile B01, limite OCI non aggiornato B06,
  quota illimitata B07, metering scollegato B09 e statistiche OCI incomplete B13.
- Test locali/mocked non sostituiscono PostgreSQL, S3, client e HA reali.
- La documentazione è stata aggiornata senza alterare il codice testato. Non è
  stata ripetuta la suite per questo solo aggiornamento documentale.

## Priorità per il prossimo ciclo

1. B01: correggere e coprire con regressioni la matrice read/upload/publish.
2. B02-B07, B28, B37: installazione, configurazione, metadati e contratti DB.
3. B08-B13: quote, accounting automatico e statistiche coerenti.
4. B14-B18: audit/fencing, poi prove DR/HA isolate con risultati reali.
5. Lifecycle, GUI, manuali e gate di qualità; estensioni/commerciale secondo il perimetro scelto.

## Regole permanenti

Mantenere inventario completato e residuo, nuovi sviluppi per revisione, test ed
esiti, problemi e prossimi passi in ogni cumulativo. Nessun commit/push/tag/release
né modifica ai server reali senza istruzione esplicita. Non dichiarare chiuse
proprietà o integrazioni non provate.

## Storico degli aggiornamenti

- 2026-10-22, r301 aggiornamento documentale: inventari C01-C24 e B01-B41 inclusi,
  audit e test globali integrati. Nessuna nuova funzionalità o correzione software.
- r301: benchmark offline autenticato e storico delle prove.
- r300: compatibilità driver recovery PostgreSQL e validazione archivi amministrativi.

### Dettaglio del ciclo r301 precedente all’audit

La sezione seguente conserva il resoconto storico originale. Per stato globale,
verifiche e priorità prevalgono le sezioni correnti sopra: l’audit successivo ha
identificato difetti non intercettati dalle regressioni del singolo ciclo.

# PackSphere — Stato dello sviluppo

Versione in sviluppo: **0.1.0-r301**, base cumulativa r300.

## Ciclo r301: strumenti operativi per il collaudo offline DR

Obiettivi verificabili: (1) misura monotona della durata, (2) budget temporale,
(3) report autenticato HMAC e pubblicazione esclusiva durevole,
(4) verifica offline con letture protette, (5) confronto dello storico per uno
stesso bundle, (6) comandi CLI con codici di uscita per CI.

Non esiste un inventario pesato dei requisiti globali: non attribuire a queste
aggiunte una percentuale del prodotto complessivo. Percentuale ciclo basata su
sei capacità e verifiche associate. Richiesta di almeno +10% globale non misurabile
con il materiale disponibile; non sostituirla con una percentuale inventata.

Stato: **6/6 capacità implementate e verificate**.

| Capacità nuova | Verifica |
| --- | --- |
| Durata monotona del rehearsal | Test con clock controllato e staging firmato reale |
| Budget temporale | Esito entro/fuori limite e rifiuto budget non finiti/booleani |
| Report autenticato durevole | HMAC, permessi 0600, collisione, race di pubblicazione, cleanup su errore |
| Verifica successiva | Chiave errata, manomissione, JSON ambiguo, link e conteggi malformati rifiutati |
| Storico confrontabile | Mediana/minimo/massimo, UUID duplicati e bundle differenti rifiutati |
| CLI e integrazione CI | Run reale, verify/history, codici 0/1/2, errori senza percorsi sensibili |

Codice: `packsphere/recovery_benchmark.py`; ingresso installabile
`packsphere-recovery-benchmark`. Documentazione operativa IT/EN in
`docs/RECOVERY_BENCHMARK_IT.md` e `docs/RECOVERY_BENCHMARK_EN.md`.

Modifica cumulativa: configurazioni operative conservate; solo i tag dei manifest
di esempio sono allineati alla r301. Nessuna dipendenza nuova richiesta.

## Vincoli conservati

Package cumulativi, versione base 0.1.0, nessun commit/push/tag/release né accesso
ai server reali senza istruzione. Barra percentuale a ogni ciclo. Configurazioni
esistenti conservate. Nessuna chiusura di garanzie non dimostrate.

## Macroaree ancora aperte

- DR: drill reale PostgreSQL/POSIX/S3, freeze di writer esterni, crash injection
  distribuita e misure RPO/RTO reali. Il benchmark r301 misura solo il rehearsal
  offline locale; non importa PostgreSQL, non ripristina S3, non attiva servizi.
- HA: fencing fisico e prove multinodo.
- Audit: copertura transazionale globale da dimostrare.
- Billing: pagamenti reali e fiscalità non certificati.
- Qualità: 1700 segnalazioni lint preesistenti in r300. Prima suite r300:
  1435 test superati, quattro fallimenti poi corretti e verificati separatamente.

## Verifiche r301

- Nuovo modulo: **30 test superati**, copertura linee/rami **92.51%** (soglia 85%), 6.47 s.
  Comando: `python -m pytest -q tests/test_r301_recovery_benchmark.py --cov=packsphere.recovery_benchmark --cov-report=term-missing --cov-fail-under=85`.
- Regressione recovery/bundle/archivi: **51 test superati**, 11.56 s.
- Lint del nuovo modulo e dei relativi test: superato.
- Metadati release: controllo r301 superato.
- Suite globale e coverage globale: non ripetuti nel ciclo r301. Le verifiche mirate
  non sostituiscono la CI completa né i test su infrastruttura reale.
- Manuali PDF: 12 rigenerati; **6 test superati** (20.16 s), inclusa presenza
  dei comandi benchmark in entrambi i manuali amministratore. Controllo visivo
  della pagina operativa IT/EN e verifica dei margini superati.
- Ingresso installabile verificato con installazione editable senza nuove dipendenze
  e invocazione di `packsphere-recovery-benchmark --help`.
- Lint globale rieseguito: **1700 segnalazioni**, stesso debito della r300;
  nessuna segnalazione nei nuovi moduli/test. CI globale non dichiarata verde.

Totale verifiche mirate r301: **87 test superati** (30 + 51 + 6).
Ciclo implementativo: **100%, 6/6 capacità**. Questo non è il completamento
complessivo di PackSphere né una dichiarazione di +10% globale.

## Prossimi passi

Eseguire la CI completa sul cumulativo, ridurre il debito preesistente di lint,
e preparare prove isolate PostgreSQL/S3 e fault injection senza modificare server
reali. La chiusura DR resta subordinata ai gate documentati in
`docs/DR_CLOSURE_GATES_R299_IT.md`.


## r310 — audit e idempotenza del ledger/outbox

- **Sviluppato:** rilevazione audit outbox usage presenti in tenant diverso dal ledger; stati di consegna invalidi (delivered+dead_letter, tentativi negativi, delivered con next_attempt_at).
- **Sviluppato:** `usage_metering.record` rifiuta replay idempotenti con outbox mancante, tenant errato o payload alterato; evita il falso positivo di registrazione corretta.
- **Test:** 18 test selettivi passati (`docs/validation/r310/targeted-tests.log`), `compileall` passato. Non eseguita suite integrale / PostgreSQL reale / collaudi DR e HA.
- **Avanzamento globale stimato:** 42.2% (81.81/194 punti); modello v1, non readiness certificata.
- **Mancante:** B08–B13 ancora da chiudere integralmente (specialmente OCI, quote concorrenti, byte-hours e riconciliazione fisica); B35 Ruff; collaudi infrastrutturali.
- **Prossimi passi:** verifiche transazionali PostgreSQL ed estensione del metering a OCI/download multiprotocollo; test full-suite e Ruff.
- **Commit:** nessun commit dichiarato dopo r301; messaggio suggerito cumulativo salvo conferma.

## r311 — hardened accounting outbox replay and delivery

- Implemented validation of billing metric kind/unit and nonnegative ledger quantity on outbox dispatch, with strict validation before manual dead-letter requeue.
- Prevented invalid event/tenant identifiers for manual requeue, added regressions for corrupted ledger and legitimate recovery.
- Tests: 41 selected passed; no full-suite, live PostgreSQL/S3, or HA/DR tests; see `docs/validation/r311`.
- Estimated product completion: 42.2% (81.87/194 weighted points); planning metric, not certified readiness.
- Remaining priorities: B08–B13 physical usage reconciliation and protocol coverage; B35 lint; production acceptance and DR/HA gates.
- Next: address multi-protocol metering and concurrent quotas; perform full suite and PostgreSQL integration.

## r312 — B08 global user reservations across tenants

- **Completed locally:** global active reservations now count against user quota across all tenants; PostgreSQL transactions lock the user before tenant admission to serialize cross-tenant checks. Added cross-tenant regression.
- **Tests:** 16/16 selected reservation tests passed (`docs/validation/r312/targeted-tests.log`); no full-suite or live PostgreSQL concurrency test.
- **Still missing:** CI/OCI ownership semantics, cross-protocol admission, live database concurrency, B09–B13, Ruff, DR/HA acceptance. B08 remains PARTIAL.
- **Global estimate:** 42.3% (82.07/194 planning points; model v1).
- **Next:** OCI/CI uploader ownership and PostgreSQL concurrency validation; expand metering, run complete CI suite.
- **Commit:** suggested cumulative since last explicitly declared commit; no commit performed.

## r313 (2026-10-22) — blocco prenotazioni

- **Codice:** `cleanup()` di prenotazioni, nel percorso globale PostgreSQL, acquisisce advisory lock per tenant coinvolti in ordine stabile prima della mutazione per allinearsi al percorso di ammissione.
- **Test:** 6/6 in `tests/test_reservations.py`, inclusa nuova regressione su scadenze di tenant diversi; log `docs/validation/r313/targeted-tests.log`.
- **Aperto:** B08 ownership CI/OCI e test di vera concorrenza su PostgreSQL; B09–B13, Ruff, HA/DR e suite integrale ancora aperti.
- **Baseline di prodotto:** invariata 42,3% (82,07/194), modello di stima v1; il piccolo hardening non costituisce avanzamento misurabile sul modello.
- **Prossimi passi:** concludere ownership CI/OCI e quota, metering multi-protocollo, riconciliazione fisica, full suite/Ruff, validazioni PostgreSQL/S3/HA.
- **Handoff:** leggere `docs/HANDOFF_STANDALONE.md`, `docs/DEVELOPMENT_SNAPSHOT.json`, backlog, baseline e questo status. Commit monoriga inglese cumulativo dall'ultimo commit dichiarato. Nessuna operazione remota eseguita.

## r316 (2026-10-22) — OCI long repository metering key and RC audit

- **Software:** new shared `packsphere/oci_metering_key.py` generates backward-compatible identity for short OCI repositories and SHA-256-based bounded identity for long names (PostgreSQL 150-character outbox event key limit). Applied consistently in OCI upload and recovery reconciliation.
- **Tests:** 23 selected tests passed, including OCI long-repository end-to-end upload and billing, reconcile, accounting replay and audit. See `docs/validation/r316/targeted-tests.log`.
- **Full suite:** attempted and interrupted by timeout (~10% progress); no fresh comprehensive pass/coverage claim. Ruff unavailable locally and could not be installed because network DNS is unavailable. See `docs/validation/r316/full-suite-timeout.log` and `RC_GATES_IT.md`.
- **Remaining:** B08–B13 not fully closed; release candidate blocked by full suite, Ruff, PostgreSQL/S3 verification, installation, HA/DR/fencing acceptance. No automatic RC declaration.
- **Global completion:** unchanged **42.8% (83.02/194)** weighted planning baseline; one hardening fix is not sufficient to change calibrated product scope.
- **Commit:** NO commit/push/tag/release; suggest a cumulative English one-line commit since last explicitly declared commit (assumed before r302 pending confirmation).

## r322 — Mirror download metering (B10, partial)

- Tenant mirror and native package mirror downloads now use shared metered streaming, supporting HEAD and single HTTP ranges; SHA-256 and no-store retained.
- Regression tests: 7/7 selected pass; Python compilation and ZIP validation separately recorded.
- Product weighted estimate: 43.7% (84.82/194), planning-grade only. B08–B13 and RC gates remain open; live socket, PostgreSQL/S3, Ruff and full suite not validated.

## GitHub r326 — 2026-12-18 Ruff formatting checkpoint

- 406 Python files reformatted; 406/406 Git blob SHA-1 matches passing disposable preview 50347995484.
- 1554 tests passed, 2 warnings in preview; Ruff findings reduced 1763 to 403, full release lint still failing.
- Normalized the historical F811 line references for formatting-safe nonregression checks; no lint debt inflation. Exact GitHub post-commit CI is pending.
- B08–B13 and live PostgreSQL/S3, HA/DR acceptance remain unfinished. Weighted progress 44.2% (85.82/194) unchanged. No RC, tag, release or production deployment performed.
