# PackSphere 0.1.0-r301 — Analisi delle funzionalità residue

Data: 22 ottobre 2026. Revisione verificata: **0.1.0-r301**.
Archivio analizzato: `PackSphere-0.1.0-r301.zip`.
SHA-256: `df5633e3d50da77fc1a15cfcaa70fa93e02653c7e1c39d987360b7f0480effc7`.

## Esito

PackSphere dispone di molti componenti funzionanti, ma non risulta ancora un
prodotto completato e validato per la produzione. Non mancano soltanto prove
su infrastruttura reale: sono presenti difetti di autorizzazione, distribuzione,
contabilizzazione, configurazione e documentazione, oltre a funzionalità ancora
parziali o assenti.

La numerazione r301 e il numero dei test non misurano il completamento funzionale.
Le barre al 100% dei cicli precedenti indicavano il completamento del singolo
blocco, non del prodotto. Questa analisi non assegna una percentuale globale
priva di una baseline pesata e approvata.

## Perimetro e metodo

- Inventario di tutti gli **82 moduli Python**, circa **15.512 righe di backend**;
  analisi AST di funzioni, rotte e superfici di mutazione.
- Esame di frontend HTML/JS/CSS, configurazioni, migrazioni, Dockerfile, Compose,
  Kubernetes, wizard, packaging, CI, documentazione e test. Lettura manuale dei
  flussi critici e delle integrazioni; ricerca trasversale dei punti d’uso.
- Lettura dei contratti e dei limiti dei moduli, evitando di considerare i vecchi
  STATUS/README come prova che una funzione sia ancora mancante o già chiusa.
- Build reale del wheel e import isolato, sonde HTTP su installazioni SQLite
  temporanee, controllo strutturale YAML e risoluzione dei capitoli PDF.
- Suite globale corrente con coverage, senza modifiche ai sorgenti.
- Confronto dell’albero controllato con lo ZIP r301: **nessuna differenza nei file
  presenti nell’archivio**. Il nome locale della cartella contiene r299, ma i
  contenuti e i metadati verificati sono r301.

L’inventario automatico copre l’intero perimetro; la revisione manuale si concentra
su comportamento e integrazioni. Non è una certificazione formale, un pentest
esaustivo o una prova di funzionamento su PostgreSQL/S3/cluster reali. Non sono
stati avviati deployment né modificati server, commit, tag o release.

## Difetti prioritari verificati

| ID | Riscontro | Implicazione |
| --- | --- | --- |
| B01 | Token creato con scope `read`: upload tramite `/api/ci/.../artifacts/...` restituisce **201** | Il permesso di sola lettura non è rispettato dalla scrittura CI |
| B02 | `mirror` è dentro `volumes` e contiene `build`, `command`, `profiles`, `restart` | Compose non espone quel servizio e la struttura non rispetta il contratto dei volumi; manca un test di validazione Compose reale |
| B03 | Dockerfile installa `postgresql-client`; il codice invoca `apt-ftparchive`, `gpg`, `createrepo_c`, `rpmkeys`, `rsync`, `scp` | Le funzioni dipendenti non sono rese disponibili dall’immagine così costruita |
| B04 | Il virtualenv è creato sotto `/opt`, ma `fpm` include soltanto `usr` | Il launcher DEB/RPM punta a un runtime escluso dal payload; riscontro statico, pacchetto nativo non costruito qui |
| B05 | Wheel costruito correttamente, import isolato: **0.1.0 r1** | Metadati release non distribuiti e ricerca del file esterna al package |
| B06 | Limite aggiornato a **512 byte**, blob OCI da **768 byte**: **201** | OCI usa il limite di avvio invece di quello amministrativo corrente |
| B07 | Tenant amministrativo e nuovo tenant senza quota risultano **5 GiB** | Il valore illimitato atteso non viene conservato nella creazione provata |
| B09 | Upload generico **32 byte**, quantità upload nella stima billing: **0** | Accounting base e ledger del billing sono scollegati |
| B13 | Dopo **32 byte generici + 768 OCI**, uso storage API: **32** | Le statistiche non rappresentano l’uso unificato |
| B28 | Coda accetta kind **80** e payload **64 KiB**, schema definisce **64/2000 caratteri** | Validazione applicativa e PostgreSQL non hanno lo stesso contratto; limite non dimostrato da SQLite |
| B31 | GUI report mirror usa navigazione diretta; endpoint senza Bearer restituisce **401** | Pulsante non compatibile con la sessione JWT della dashboard |
| B34 | Manuale ADMIN: **63 su 78 riferimenti sorgente saltati** per lingua | I PDF esistono e hanno metadati validi, ma non includono tutti i capitoli indicati nel generatore |
| B37 | Realm OCI usa URL pubblico di default `localhost`; wizard/manifest non propagano il relativo parametro | Autenticazione di un registry privato esposto esternamente richiede correzione/configurazione aggiuntiva |

Le sonde HTTP sono state eseguite solo contro applicazioni temporanee locali.
Il problema di autorizzazione non richiede un’amministrazione del server da parte
del titolare del token: basta una credenziale tenant emessa come `read`.

## Stato per area funzionale

| Area | Già presente | Cosa resta |
| --- | --- | --- |
| Utenti e tenant | Login locale, ruoli, creazione utenti/tenant, membership, cambio password | Scope CI corretto, lifecycle utenti/membership e revoche, comportamento quota illimitata |
| File generici | Upload limitato, hash SHA-256, download pubblico/privato, journal POSIX | Cancellazione/retention/versioni secondo perimetro, metering completo e quote coerenti |
| Storage | POSIX, NFS/CephFS pre-montati, S3 per file generici | S3 non copre nativamente tutti i repository/OCI; recovery e statistiche unificate |
| APT/RPM | Generazioni, pubblicazione, firma/verifica, trust isolato e rollback | Tool nell’immagine, ciclo chiavi operativo, fencing rollback e test APT/DNF reali |
| OCI | Push/pull, upload resumable, manifest/index, tag, token e policy private | Limiti dinamici, lifecycle/GC, interoperabilità client reale e delimitazione della conformità |
| Mirroring | HTTP(S), DAV(S), FTP(S), S3, rsync/SCP, snapshot e diagnostica | Compose, tool esterni, collaudi protocolli; autenticazione OCI remota più generale e layer grandi se richiesti |
| Quote | Admission tenant, reservation persistenti, scadenza e pulizia | Attribuzione utente CI/OCI, concorrenza cross-tenant e statistiche coerenti |
| Accounting | Usage upload e API per inserire eventi ledger/outbox | Ingestione automatica upload/download/storage-time/publish e riconciliazione uniforme |
| Billing amministrativo | Preventivi, bozze, review, ricevute manuali, portfolio/closeout e verifiche | Non è pagamento, abbonamento, incasso bancario verificato o fattura fiscale |
| Code e worker | Lease, retry, heartbeat, scadenza e scheduler OCI | Contratti DB, perimetro concorrenza globale, admission dei percorsi sincroni e prove HA |
| Audit | Registro persistente, preflight, integrazioni transazionali, export/retention | Copertura delle mutazioni OCI/worker, esiti atomici dove applicabili e riconciliazione dei side effect |
| Backup e DR | Dump DB, bundle offline, S3 export/restore, configurazione e segreti cifrati, checkpoint, readiness e benchmark | Freeze globale reale, intero fencing cooperativo, drill distribuito, RPO/RTO reali e collaudi failure |
| HA | Primitive PostgreSQL, lease e lock applicativi | Fencing fisico, topologia storage/DB appropriata, split-brain e failover reali |
| GUI | File, tenant, creazione utenti, backup, mirror e audit | Molte API/CLI non hanno flussi GUI; download report, gestione estesa e traduzioni incomplete |
| Deployment/release | Wizard Docker/Podman/Kubernetes/native, manifest, workflow e PDF | Errori payload/configurazione, migrazioni governate, packaging e matrice piattaforme |

## Distinzioni che evitano falsi avanzamenti

1. **Implementato ma non collaudato su infrastruttura reale** non significa
   “codice da riscrivere”: vale per molte primitive PostgreSQL/S3 e HA.
2. **API/CLI presente** non significa “funzionalità disponibile dalla GUI”.
3. **Digest/HMAC valido** prova integrità/autenticazione del documento secondo il
   modello della chiave; non prova che il pagamento, il freeze o il failover
   dichiarato sia avvenuto realmente.
4. **S3 supportato per file generici** non significa “tutta l’applicazione S3-native”.
5. **DAV in sola lettura** è una scelta implementata e dichiarata. Non è un bug
   che PUT/MOVE siano negati, salvo cambiare esplicitamente il requisito.
6. **Benchmark offline** r301 è una funzione reale e verificata; non importa
   PostgreSQL, non ripristina il bucket remoto e non misura RTO/RPO di produzione.
7. **Test con mock dei servizi esterni** verificano il contratto locale, non
   sostituiscono un drill o una verifica con client reali.

## Documentazione: verifica delle omissioni

Il generatore costruisce sempre `nome + '_' + lingua + '.md'`. Molti elementi
SOURCES contengono già `_EN` o `_IT`, quindi il file cercato non esiste e viene
saltato in silenzio. Il nuovo capitolo benchmark r301 è correttamente incluso;
il problema resta su molti capitoli precedenti.

| Manuale | Riferimenti | Inclusi per lingua | Saltati per lingua |
| --- | ---: | ---: | ---: |
| USER | 12 | 8 | 4 |
| ADMIN | 78 | 15 | 63 |
| DEPLOYMENT | 51 | 11 | 40 |
| DEVELOPER | 22 | 8 | 14 |
| SECURITY | 44 | 7 | 37 |
| PROJECT | 59 | 9 | 50 |

Questi sono conteggi dei riferimenti nel generatore, non capitoli unici: alcune
liste contengono entrambe le lingue. Non si devono sommare come funzionalità
mancanti. La verifica precedente di esistenza, pagine e metadati dei PDF non
provava la completezza dei contenuti.

## Qualità del codice e CI

`ruff check .` produce **1700 segnalazioni**. Le più numerose sono E701 (693),
E702 (641), F401 (185) e F811 (104). Molte ridefinizioni riguardano fixture/import
nei test. Le segnalazioni S* richiedono revisione contestuale: non sono una lista
di vulnerabilità tutte confermate. La CI si ferma comunque sul gate Ruff,
indipendentemente dall’esito della suite di test.

La build del wheel riesce; questo non prova un’installazione corretta: l’import
isolato dimostra il difetto dei metadati. Docker/Podman, cluster Kubernetes e fpm
non sono disponibili nell’ambiente e non sono stati usati per installazioni
reali. Il controllo Compose è strutturale, non una chiamata al runtime Compose.

## Test e coverage sull’intero cumulativo

Comando: `python -m pytest -q --cov=packsphere --cov-report=json:audit-r301-coverage.json --cov-report=term --cov-fail-under=70`.

- **1.471 test passati**, **0 falliti**, **2 warning**.
- Durata: **878,61 secondi** (14 minuti e 38 secondi).
- Copertura aggregata linee/rami: **77,66%**, soglia richiesta **70% superata**.
- I warning riguardano una deprecazione TestClient/httpx e una chiave breve usata
  nel test `test_core.py::test_token`; non provano una chiave breve in produzione.
- **CI complessiva non verde**: il gate Ruff resta fallito.

La suite attuale è verde ma non intercetta le anomalie riprodotte separatamente.
Passare i test significa soddisfare gli assert presenti, non aver completato tutte
le funzionalità. I nuovi casi di autorizzazione, limiti OCI, contabilità, packaging
e capitoli dei manuali devono diventare regressioni prima delle correzioni.

Le prove esterne PostgreSQL/S3/cluster/client reali non sono state eseguite qui.
La build wheel è invece reale e il difetto dei metadati è osservato su import
isolato, indipendente dal percorso editable usato nello sviluppo.

## Ordine di completamento consigliato

1. Correggere **B01** e aggiungere una matrice read/upload/publish su tutti i
   percorsi, prima di esporre il servizio a utenti non fidati.
2. Rendere distribuibile ciò che esiste: **B02–B07, B28, B37**. Validare veri
   artefatti di installazione e configurazione, non solo il sorgente.
3. Collegare accounting, quote e billing: **B08–B13**; il billing commerciale non
   dovrebbe dipendere da eventi inseriti manualmente al posto dei consumi reali.
4. Completare copertura audit/fencing e lifecycle; poi eseguire i collaudi DR/HA
   su ambienti isolati. Non chiudere DR aggiungendo soltanto altri report locali.
5. Chiudere GUI/documentazione/CI e la matrice delle piattaforme dichiarate.
6. Trattare **S3-native completo, SFTP, mount OCI e capacità avanzate di replica**
   come estensioni da confermare, non come difetti automaticamente obbligatori.
   Pagamenti e fiscalità sono un perimetro commerciale distinto.

## Baseline del lavoro residuo

Il backlog allegato contiene **41 voci** con ID stabile, priorità, stato,
evidenza e criterio di chiusura: **28 core**, **5 di validazione/infrastruttura**,
**5 estensioni**, **2 commerciali**, **1 di materiale di release**.

Non sono 41 bug: includono difetti, integrazioni parziali, funzioni assenti,
collaudi e decisioni di perimetro. Hanno costi diversi. Un eventuale avanzamento
futuro può essere espresso come voci chiuse sul backlog scelto e congelato,
mostrando gli ID e i test: non va presentato come percentuale complessiva del
prodotto. Le estensioni non diventano requisiti obbligatori per il solo fatto di
essere elencate qui.

## Backlog dettagliato

### B01 · P0 · Scope delle credenziali CI

**Stato:** Difetto riprodotto. **Perimetro:** core.

Una credenziale read effettua upload CI con HTTP 201.

**Evidenza:** `packsphere/app.py:963-980`.

**Chiusura:** Il token read ottiene 403 per ogni scrittura CI; upload/publish hanno una matrice di autorizzazione testata.

### B02 · P1 · Compose e servizio mirror

**Stato:** Difetto statico confermato. **Perimetro:** core.

mirror è sotto volumes anziché services; contiene chiavi di servizio non valide per un volume. Il wizard copia questa struttura.

**Evidenza:** `docker-compose.yml; scripts/install_packsphere.py:109-120`.

**Chiusura:** docker/podman compose config valida il file; il profilo mirror crea il servizio corretto.

### B03 · P1 · Prerequisiti immagine container

**Stato:** Integrazione incompleta. **Perimetro:** core.

Dockerfile installa soltanto postgresql-client; APT/RPM e rsync/SCP richiedono altri eseguibili.

**Evidenza:** `Dockerfile; packsphere/repositories.py:106,420-453; packsphere/mirror.py:333-337`.

**Chiusura:** Nell’immagine sono presenti e collaudati gli strumenti supportati, oppure le capacità non disponibili sono rilevate prima di accettare i job.

### B04 · P1 · Pacchetti DEB/RPM funzionanti

**Stato:** Difetto statico confermato. **Perimetro:** core.

fpm include solo usr ma il virtualenv viene creato in opt; il launcher punta a un runtime escluso dal pacchetto.

**Evidenza:** `packaging/build.sh:5-17`.

**Chiusura:** Installazione del pacchetto in ambiente pulito e avvio API/CLI senza sorgenti di sviluppo; contenuto opt incluso.

### B05 · P1 · Metadati release nel wheel

**Stato:** Difetto riprodotto. **Perimetro:** core.

Wheel compilato e importato in isolamento riporta 0.1.0-r1: VERSION/REVISION/BUILD_INFO non sono inclusi e __init__ cerca fuori dal package.

**Evidenza:** `packsphere/__init__.py; pyproject.toml [tool.setuptools.package-data]`.

**Chiusura:** Wheel installato isolatamente e /healthz riportano r301 o la revisione corrente, con test automatico sul wheel.

### B06 · P1 · Limite upload dinamico OCI

**Stato:** Difetto riprodotto. **Perimetro:** core.

Dopo impostazione amministrativa a 512 byte un blob OCI da 768 byte viene accettato; il router conserva il limite iniziale.

**Evidenza:** `packsphere/app.py:1183; packsphere/oci.py:65; packsphere/app.py:744`.

**Chiusura:** Stesso limite persistente applicato a file, CI, OCI monolitico e resumable, inclusi aggiornamenti runtime.

### B07 · P1 · Tenant con quota illimitata

**Stato:** Difetto riprodotto. **Perimetro:** core.

Il tenant amministrativo e il nuovo tenant creato senza quota risultano a 5 GiB anziché None: il default SQLAlchemy prevale sul valore None inserito.

**Evidenza:** `packsphere/db.py:18-24; packsphere/app.py:872-881`.

**Chiusura:** Il tenant illimitato salva SQL NULL e torna quota_bytes=null; resta distinto da zero e dalla quota di default.

### B08 · P1 · Quote utente coerenti fra protocolli e tenant

**Stato:** Parziale, concorrenza da provare. **Perimetro:** core.

OCI riserva con user_id=None; CI non attribuisce uploader_id. La serializzazione è per tenant mentre il consumo utente è globale.

**Evidenza:** `packsphere/app.py:1009-1016,1136-1151; packsphere/reservations.py:37-70`.

**Chiusura:** Proprietario dei consumi definito e verificato per file/CI/OCI; test PostgreSQL concorrenti cross-tenant e ricalcolo sotto lock.

### B09 · P1 · Metering automatico degli upload

**Stato:** Difetto riprodotto. **Perimetro:** core.

Upload file registra Usage ma la stima billing legge LedgerEvent; dopo upload da 32 byte la quantità upload del billing resta zero.

**Evidenza:** `packsphere/app.py:1016,1249,1374; packsphere/billing.py:17-27`.

**Chiusura:** Upload file/CI/OCI producono eventi ledger e outbox idempotenti nella transazione corretta, senza doppio conteggio.

### B10 · P1 · Metering automatico dei download

**Stato:** Non implementato nel flusso. **Perimetro:** core.

Manca un emettitore dei byte effettivamente inviati per file, DAV, OCI e repository; il codice download rinvia esplicitamente a una pipeline streaming-safe.

**Evidenza:** `packsphere/app.py:1271-1287; packsphere/webdav.py:160-170; packsphere/oci.py:635-655`.

**Chiusura:** Conteggio del trasferimento reale, richieste Range/HEAD e trasferimenti interrotti, idempotenza e isolamento tenant testati.

### B11 · P1 · Campionamento storage byte-hours

**Stato:** Non implementato nel flusso. **Perimetro:** core.

La tariffa esiste ma non è presente un campionatore periodico che generi storage_byte_hours.

**Evidenza:** `packsphere/billing.py:7-15; packsphere/worker.py; packsphere/app.py:1360`.

**Chiusura:** Campionamento persistente temporale per tenant, ripresa dopo crash e assenza di doppio conteggio.

### B12 · P1 · Metering automatico publish_jobs

**Stato:** Non implementato nel flusso. **Perimetro:** core.

La metrica è ammessa nel ledger ma la pubblicazione APT/RPM non la emette automaticamente.

**Evidenza:** `packsphere/app.py:1029-1049,1289-1307,1360; packsphere/repositories.py:474`.

**Chiusura:** Un job effettivo produce un solo evento di pubblicazione con politica esplicita per fallimenti e retry.

### B13 · P1 · Statistiche e contabilizzazione storage unificate

**Stato:** Difetto riprodotto. **Perimetro:** core.

Dopo 32 byte generici e 768 byte OCI, usage restituisce storage_bytes=32. Le quote tengono conto anche di OCI ma la dashboard no.

**Evidenza:** `packsphere/app.py:1669-1673; packsphere/app.py:1131-1151`.

**Chiusura:** Statistiche, quote, ledger e dashboard concordano sulle famiglie di oggetti incluse e sulla deduplicazione.

### B14 · P1 · Audit globale delle operazioni

**Stato:** Parziale. **Perimetro:** core.

Molte API usano audit nella transazione; /v2 non rientra nella selezione del middleware e non c’è audit nei mutatori OCI. Preflight e outcome separati non rendono atomiche le operazioni esterne.

**Evidenza:** `packsphere/app.py:157-212; packsphere/audit.py:87-101; packsphere/oci.py`.

**Chiusura:** Matrice di tutte le mutazioni API/OCI/worker; esito persistente e correlato, comportamento in caso di failure e incongruenze riconciliate.

### B15 · P1 · Copertura completa del writer fencing cooperativo

**Stato:** Parziale. **Perimetro:** core.

Il lock degli store copre put ma non l’intero commit metadati; rollback repository non riceve il contesto di recovery fencing. I manifest non impostano la variabile opzionale.

**Evidenza:** `packsphere/storage.py:47-60; packsphere/app.py:1246-1260,1317-1324; packsphere/repositories.py:80-89; docker-compose.yml`.

**Chiusura:** Ogni mutazione rilevante mantiene il lock fino a commit/fsync, inclusi rollback e worker; configurazione coerente e test del blocco durante cattura.

### B16 · P1 · Fencing fisico dei writer esterni

**Stato:** Non realizzato dal software. **Perimetro:** infrastructure.

I lock advisory sono cooperativi e non impediscono scritture dirette PostgreSQL/POSIX/S3; la freeze assertion è fornita dall’esterno.

**Evidenza:** `packsphere/writer_fencing.py; packsphere/coordinated_capture.py:139-158`.

**Chiusura:** Barriera esterna concreta documentata e testata, inclusi writer non cooperanti e generazioni/revoche.

### B17 · P1 · Drill DR distribuito completo

**Stato:** Da collaudare e integrare. **Perimetro:** infrastructure.

Esistono backup, import isolato e restore S3 separati, ma il drill/benchmark automatico resta locale e non certifica RPO/RTO di produzione.

**Evidenza:** `packsphere/recovery_run.py; packsphere/recovery_drill.py; packsphere/recovery_benchmark.py; docs/DR_CLOSURE_GATES_R299_IT.md`.

**Chiusura:** Drill su PostgreSQL+POSIX+S3 isolati, dati applicativi confrontati, gestione dei segreti controllata, failure injection e misure RPO/RTO.

### B18 · P1 · HA e failover multinodo

**Stato:** Da collaudare e integrare. **Perimetro:** infrastructure.

Lease e lock esistono, ma non c’è dimostrazione di split-brain/failover; esempio Kubernetes API singola e PVC ReadWriteOnce con quattro queue worker.

**Evidenza:** `packsphere/jobqueue.py; packsphere/publication_barrier.py; deploy/kubernetes.yaml:13,20,112`.

**Chiusura:** Topologia realmente HA con storage/database appropriati, perdita nodo/rete/DB e ripresa senza pubblicazioni concorrenti.

### B19 · P3 · Storage S3-native per repository e OCI

**Stato:** Limite architetturale dichiarato. **Perimetro:** extension.

S3 è backend dei file generici; metadata APT/RPM e registry OCI restano POSIX. Il reconciliation worker rifiuta S3.

**Evidenza:** `packsphere/app.py:675-678; packsphere/oci.py:117-125; packsphere/publication_recovery_worker.py:125`.

**Chiusura:** Se incluso nel perimetro di prodotto: backend nativo e recovery coerenti; altrimenti mantenere esplicita l’architettura ibrida, senza dichiarare supporto totale S3.

### B20 · P2 · Conformità e interoperabilità OCI

**Stato:** Sottoinsieme implementato. **Perimetro:** infrastructure.

Il router dichiara non completa conformità; mancano endpoint per catalogo/referrers e cancellazione di manifest/blob pubblicati. Da separare requisiti client reali e spec opzionali.

**Evidenza:** `packsphere/oci.py:1-4,372-807`.

**Chiusura:** Matrice versionata Docker/Podman/ORAS/Apptainer, suite di conformità scelta e test reali; supporto dichiarato limitato ai risultati ottenuti.

### B21 · P2 · Lifecycle OCI e garbage collection

**Stato:** Non implementato come ciclo completo. **Perimetro:** core.

Maintenance elimina sessioni upload scadute, non oggetti pubblicati non più referenziati; mancano rimozione tag/manifest e GC con protezioni concorrenza.

**Evidenza:** `packsphere/oci_maintenance.py; packsphere/oci.py`.

**Chiusura:** Delete/retention/GC con reachability, grace period e aggiornamento quote/ledger, senza rimuovere blob in uso.

### B22 · P2 · Lifecycle dei file e dei tenant

**Stato:** Parziale. **Perimetro:** core.

Upload e lettura presenti; non risultano API di cancellazione file/tenant o sostituzione controllata dei file generici. Le generazioni APT/RPM non sono versioni dei file generici.

**Evidenza:** `packsphere/app.py elenco rotte; packsphere/db.py`.

**Chiusura:** Definire le operazioni supportate e implementare cancellazione/retention/recupero quote e politica di sostituzione con autorizzazioni e audit.

### B23 · P3 · Mount virtuali OCI

**Stato:** Non presenti. **Perimetro:** extension.

Il namespace DAV espone files e repositories, non un filesystem virtuale OCI. Il vecchio stato li lasciava pendenti.

**Evidenza:** `packsphere/webdav.py:58-122; STATUS.md sezione r22`.

**Chiusura:** Se confermato come requisito: namespace virtuale OCI in lettura, autorizzazioni e collaudi di mount.

### B24 · P3 · Gateway SFTP

**Stato:** Non presente. **Perimetro:** extension.

Nessun server/gateway SFTP; il protocollo scp nel mirror è un client in uscita e non fornisce accesso SFTP a PackSphere.

**Evidenza:** `packsphere/mirror.py:333-337; STATUS.md sezione r22`.

**Chiusura:** Se confermato come requisito: gateway autenticato e tenant-scoped, con politica read/write e test di un client reale.

### B25 · P2 · Negoziazione autenticazione OCI remota

**Stato:** Limitata al token fornito. **Perimetro:** extension.

Pull/import usano un Bearer già fornito; non implementano ottenimento e rinnovo del token da WWW-Authenticate del registry sorgente.

**Evidenza:** `packsphere/oci_remote_pull.py:49-82; packsphere/oci_mirror_import.py:169-205`.

**Chiusura:** Se richiesto per registry terzi: challenge, scope/service, rinnovo, credential isolation e test su registry autenticato.

### B26 · P2 · Replica OCI con blob oltre 128 MiB

**Stato:** Limite dichiarato, perimetro incoerente. **Perimetro:** extension.

Il downloader/configurazione ammette decine di GiB, ma ogni blob del layout importer è limitato a 128 MiB e letto in memoria.

**Evidenza:** `packsphere/oci_mirror_import.py:68-119; packsphere/oci_replica.py:36-38`.

**Chiusura:** Se i layer grandi sono richiesti: import streaming con limite configurabile e integrità; altrimenti rifiuto coerente in preflight prima del download.

### B27 · P1 · Migrazioni DB gestite

**Stato:** Parziale. **Perimetro:** core.

Ci sono SQL manuali ma nessun runner/schema versioning automatico. create_all non aggiorna colonne delle tabelle già presenti.

**Evidenza:** `packsphere/app.py:128-130; migrations/0002-0009; packsphere/db.py`.

**Chiusura:** Upgrade riproducibile da revisioni supportate, schema versionato, backup e test su PostgreSQL reale.

### B28 · P1 · Contratto coda e schema PostgreSQL

**Stato:** Disallineamento statico confermato. **Perimetro:** core.

enqueue accetta kind fino a 80 e payload fino a 64 KiB, ma DB e migrazione definiscono VARCHAR(64) e VARCHAR(2000). SQLite non dimostra il rispetto di questi limiti.

**Evidenza:** `packsphere/jobqueue.py:42-52; packsphere/db.py:114-118; migrations/0003_jobs_quotas_limits.sql`.

**Chiusura:** Limiti condivisi fra validatore, schema e migrazioni; test PostgreSQL sui confini e rifiuti prima del commit.

### B29 · P2 · Concorrenza globale delle operazioni costose

**Stato:** Parziale. **Perimetro:** core.

Il limite limita i job della coda; backup immediato e pubblicazione repository possono essere eseguiti direttamente dalle API sincrone.

**Evidenza:** `packsphere/app.py:611-616,1029-1049,1289-1307; packsphere/jobqueue.py:109`.

**Chiusura:** Definire il perimetro del limite; tutte le operazioni incluse passano da admission coerente, con stato e cancellazione/timeout documentati.

### B30 · P2 · Completezza della GUI operativa

**Stato:** Parziale. **Perimetro:** core.

Dashboard file, utenti, backup, mirror e audit presenti; assenti pannelli completi per publish/rollback, credenziali, membership, quote, OCI, billing e DR. API/CLI non equivalgono a GUI completa.

**Evidenza:** `packsphere/static/index.html; packsphere/static/site.js`.

**Chiusura:** Matrice API/CLI/GUI e flussi richiesti implementati con errori, progressi, autorizzazioni e verifiche browser.

### B31 · P2 · Download report mirror dalla GUI

**Stato:** Difetto riprodotto nel contratto HTTP. **Perimetro:** core.

Il pulsante usa window.location.href senza Authorization; l’endpoint protetto richiede Bearer e senza header torna 401.

**Evidenza:** `packsphere/static/site.js:refreshMirrorJobs; packsphere/app.py:511`.

**Chiusura:** Download via fetch autenticata e Blob o meccanismo equivalente, verificato con sessione UI ordinaria.

### B32 · P2 · Traduzione completa IT/EN

**Stato:** Parziale. **Perimetro:** core.

Il toggle modifica solo elementi con data-en; numerose etichette e messaggi JavaScript rimangono in inglese o misti.

**Evidenza:** `packsphere/static/index.html; packsphere/static/site.js:language`.

**Chiusura:** Catalogo completo, messaggi dinamici inclusi, scelta persistente e verifica di tutti i flussi principali in entrambe le lingue.

### B33 · P2 · Readiness e osservabilità operativa

**Stato:** Parziale. **Perimetro:** core.

/healthz è una risposta statica; readiness Kubernetes non controlla DB/storage. Non risultano endpoint metriche o allarmi integrati sui job e dead-letter.

**Evidenza:** `packsphere/app.py:673-678; deploy/kubernetes.yaml:34-35; packsphere/worker.py`.

**Chiusura:** Separare liveness/readiness, verificare dipendenze con timeout e rendere osservabili code, outbox, spazio, backup e failure.

### B34 · P1 · Documentazione e manuali completi

**Stato:** Difetto statico confermato. **Perimetro:** core.

I riferimenti già suffissati _IT/_EN ricevono un secondo suffisso nel generatore e sono saltati. Esempio ADMIN: 63/78 riferimenti non risolti per lingua. Roadmap e documenti base restano r1.

**Evidenza:** `scripts/build_manuals.py:54-62,263-266; docs/PROJECT_IT.md; docs/ROADMAP_IT.md`.

**Chiusura:** Resolver sorgenti corretto per lingua, nessuna omissione silenziosa, manifest capitoli verificato e stato corrente consolidato.

### B35 · P1 · Lint globale e controlli statici

**Stato:** Gate CI fallito. **Perimetro:** core.

1700 segnalazioni: soprattutto E701/E702, import inutilizzati e ridefinizioni fixture; non sono 1700 vulnerabilità confermate. La CI esegue ruff come gate.

**Evidenza:** `pyproject.toml [tool.ruff]; .github/workflows/ci.yml:19-20`.

**Chiusura:** Lint verde con correzioni mirate e nessuna disabilitazione indiscriminata; nuova regressione dopo modifiche.

### B36 · P1 · Validazione release e piattaforme

**Stato:** Da completare. **Perimetro:** infrastructure.

CI definisce build su Ubuntu, non una matrice reale EL9/EL10/Debian, client APT/DNF/OCI e cluster. Le unità/test mocked non costituiscono certificazione reale.

**Evidenza:** `.github/workflows/ci.yml; packaging/build.sh; tests/`.

**Chiusura:** Test di installazione/upgrade, firma e accesso client reali su piattaforme dichiarate; artefatti e report riproducibili.

### B37 · P1 · URL pubblico e challenge OCI nel deployment

**Stato:** Configurazione incompleta. **Perimetro:** core.

Il realm OCI usa public_base_url, default localhost; wizard, Compose e manifest non propagano PACKSPHERE_PUBLIC_BASE_URL anche quando è scelto un host pubblico.

**Evidenza:** `packsphere/config.py:14; packsphere/app.py:1120; scripts/install_packsphere.py; docker-compose.yml`.

**Chiusura:** Host pubblico HTTPS propagato e validato; un client esterno riceve il realm del server effettivo e completa login/pull.

### B38 · P2 · Materiale della release

**Stato:** Aperto esplicito. **Perimetro:** release.

LICENSE è un avviso con link e dichiara esplicitamente che il testo completo va incluso prima della release pubblica.

**Evidenza:** `LICENSE; .github/workflows/ci.yml`.

**Chiusura:** Includere nella distribuzione il testo di licenza richiesto dal progetto e verificarne presenza nel sorgente e negli artefatti.

### B39 · P1 · Abbonamenti e pagamenti effettivi

**Stato:** Non implementati. **Perimetro:** commercial.

Piani e preventivi sono simulazioni; le ricevute sono riferimenti inseriti manualmente e non verifiche di incasso. Nessuna integrazione provider/subscription/payment intent/webhook.

**Evidenza:** `packsphere/billing.py; packsphere/billing_receipts.py; packsphere/billing_settlement.py; packsphere/app.py:1406`.

**Chiusura:** Se il perimetro include servizio commerciale: contratto provider, flusso pagamento/subscription, webhook verificati e idempotenti, riconciliazione reale e casi di errore testati.

### B40 · P1 · Emissione di documenti fiscali

**Stato:** Non implementata. **Perimetro:** commercial.

I documenti e le bozze sono esplicitamente NON_FISCAL; approvazione e closeout non emettono fatture fiscali.

**Evidenza:** `packsphere/invoice_drafts.py; packsphere/billing_document.py; packsphere/billing_closeout.py`.

**Chiusura:** Se richiesto dal servizio commerciale: requisiti fiscali validati dai responsabili e integrazione dedicata; tenere separati i documenti amministrativi esistenti.

### B41 · P2 · Lifecycle utenti e membership

**Stato:** Parziale. **Perimetro:** core.

API per creazione utenti, cambio password e aggiunta membership presenti; non risultano disabilitazione/rimozione utenti o modifica/revoca membership. I JWT utente non hanno un meccanismo di revoca server-side prima della scadenza.

**Evidenza:** `packsphere/app.py:680-738,858-913; packsphere/security.py`.

**Chiusura:** Gestione delle operazioni di amministrazione richieste, revoca accessi e sessioni secondo politica esplicita, controllo degli owner rimasti e test di autorizzazione.


## Copertura per modulo nell’esecuzione corrente

Percentuali aggregate linee/rami prodotte da coverage.py. Una percentuale alta non
certifica completezza delle funzioni o integrazione con servizi reali.

| Modulo | Coverage | Istruzioni | Linee mancanti | Rami mancanti |
| --- | ---: | ---: | ---: | ---: |
| `packsphere/__init__.py` | 100.00% | 5 | 0 | 0 |
| `packsphere/app.py` | 73.12% | 1350 | 319 | 132 |
| `packsphere/artifact_reconcile.py` | 72.49% | 133 | 36 | 16 |
| `packsphere/artifact_snapshot.py` | 81.00% | 151 | 17 | 25 |
| `packsphere/audit.py` | 92.44% | 199 | 13 | 9 |
| `packsphere/audit_bundle.py` | 78.37% | 148 | 25 | 20 |
| `packsphere/audit_cli.py` | 84.32% | 182 | 25 | 12 |
| `packsphere/audit_evidence.py` | 75.52% | 174 | 34 | 36 |
| `packsphere/audit_worker.py` | 48.84% | 64 | 32 | 12 |
| `packsphere/backup_catalog_auth.py` | 83.43% | 121 | 16 | 13 |
| `packsphere/backup_integrity.py` | 85.29% | 72 | 7 | 8 |
| `packsphere/backup_inventory.py` | 88.73% | 102 | 7 | 9 |
| `packsphere/backup_restore.py` | 50.27% | 135 | 61 | 31 |
| `packsphere/backup_worker.py` | 57.72% | 93 | 37 | 15 |
| `packsphere/backups.py` | 59.92% | 179 | 63 | 32 |
| `packsphere/billing.py` | 94.87% | 27 | 1 | 1 |
| `packsphere/billing_audit.py` | 92.73% | 39 | 2 | 2 |
| `packsphere/billing_closeout.py` | 88.60% | 117 | 11 | 11 |
| `packsphere/billing_closeout_cli.py` | 65.18% | 88 | 29 | 10 |
| `packsphere/billing_document.py` | 100.00% | 20 | 0 | 0 |
| `packsphere/billing_draft_store.py` | 88.89% | 56 | 6 | 2 |
| `packsphere/billing_portfolio.py` | 76.41% | 166 | 34 | 33 |
| `packsphere/billing_portfolio_cli.py` | 35.79% | 77 | 48 | 13 |
| `packsphere/billing_receipt_ledger.py` | 85.82% | 87 | 11 | 9 |
| `packsphere/billing_receipts.py` | 90.40% | 133 | 12 | 5 |
| `packsphere/billing_reconciliation.py` | 100.00% | 12 | 0 | 0 |
| `packsphere/billing_review.py` | 91.43% | 54 | 4 | 2 |
| `packsphere/billing_settlement.py` | 82.35% | 28 | 4 | 2 |
| `packsphere/billing_statement.py` | 90.70% | 33 | 2 | 2 |
| `packsphere/cli.py` | 0.00% | 7 | 7 | 0 |
| `packsphere/config.py` | 100.00% | 30 | 0 | 0 |
| `packsphere/coordinated_capture.py` | 92.08% | 269 | 20 | 7 |
| `packsphere/db.py` | 100.00% | 191 | 0 | 0 |
| `packsphere/github_oidc.py` | 81.52% | 58 | 10 | 7 |
| `packsphere/invoice_drafts.py` | 86.09% | 77 | 10 | 6 |
| `packsphere/jobqueue.py` | 92.82% | 153 | 8 | 6 |
| `packsphere/mirror.py` | 65.90% | 589 | 176 | 119 |
| `packsphere/mirror_audit.py` | 90.36% | 63 | 5 | 3 |
| `packsphere/mirror_fencing.py` | 98.88% | 69 | 0 | 1 |
| `packsphere/mirror_job_reports.py` | 86.21% | 143 | 16 | 12 |
| `packsphere/mirror_reconcile.py` | 82.78% | 115 | 18 | 8 |
| `packsphere/oci.py` | 81.01% | 655 | 106 | 70 |
| `packsphere/oci_layout_verify.py` | 80.41% | 69 | 9 | 10 |
| `packsphere/oci_maintenance.py` | 77.60% | 244 | 50 | 36 |
| `packsphere/oci_mirror_import.py` | 84.33% | 190 | 20 | 22 |
| `packsphere/oci_remote_pull.py` | 79.84% | 172 | 24 | 26 |
| `packsphere/oci_replica.py` | 94.41% | 111 | 2 | 7 |
| `packsphere/oci_replica_scheduler.py` | 94.32% | 64 | 4 | 1 |
| `packsphere/offline_bundle.py` | 70.87% | 397 | 98 | 66 |
| `packsphere/outbox.py` | 91.72% | 119 | 7 | 7 |
| `packsphere/outbox_cli.py` | 91.67% | 82 | 6 | 3 |
| `packsphere/post_restore_smoke.py` | 73.42% | 156 | 37 | 22 |
| `packsphere/postgres_online_backup.py` | 85.11% | 157 | 19 | 16 |
| `packsphere/production_gates.py` | 87.32% | 149 | 15 | 12 |
| `packsphere/publication_barrier.py` | 100.00% | 32 | 0 | 0 |
| `packsphere/publication_journal.py` | 73.05% | 220 | 52 | 38 |
| `packsphere/publication_recovery_worker.py` | 58.82% | 107 | 43 | 20 |
| `packsphere/queue_worker.py` | 36.44% | 184 | 107 | 43 |
| `packsphere/receipt_bundle.py` | 79.08% | 99 | 17 | 15 |
| `packsphere/receipt_bundle_cli.py` | 0.00% | 33 | 33 | 4 |
| `packsphere/receipt_ledger_verify_cli.py` | 81.48% | 42 | 5 | 5 |
| `packsphere/recovery_benchmark.py` | 92.51% | 165 | 9 | 8 |
| `packsphere/recovery_drill.py` | 57.04% | 108 | 45 | 16 |
| `packsphere/recovery_pg_evidence.py` | 58.47% | 166 | 67 | 36 |
| `packsphere/recovery_postgres.py` | 85.71% | 30 | 3 | 3 |
| `packsphere/recovery_readiness.py` | 75.25% | 126 | 38 | 12 |
| `packsphere/recovery_run.py` | 86.29% | 303 | 32 | 26 |
| `packsphere/recovery_set.py` | 77.86% | 199 | 44 | 16 |
| `packsphere/repositories.py` | 71.58% | 436 | 112 | 71 |
| `packsphere/reservation_worker.py` | 60.45% | 94 | 38 | 15 |
| `packsphere/reservations.py` | 96.72% | 82 | 1 | 3 |
| `packsphere/s3_bucket_configuration.py` | 78.80% | 147 | 26 | 20 |
| `packsphere/s3_recovery.py` | 84.88% | 369 | 47 | 33 |
| `packsphere/security.py` | 100.00% | 9 | 0 | 0 |
| `packsphere/signer_rotation.py` | 85.98% | 85 | 9 | 6 |
| `packsphere/signing_policy.py` | 97.18% | 51 | 1 | 1 |
| `packsphere/source_consistency.py` | 87.37% | 71 | 7 | 5 |
| `packsphere/storage.py` | 82.24% | 116 | 17 | 10 |
| `packsphere/trust_check.py` | 83.33% | 32 | 4 | 3 |
| `packsphere/webdav.py` | 67.74% | 162 | 40 | 40 |
| `packsphere/worker.py` | 90.62% | 46 | 2 | 4 |
| `packsphere/writer_fencing.py` | 83.78% | 60 | 11 | 1 |
