# Metering and recovery / Contabilizzazione e ripristino

## English

Apply the applicable migrations, including 0011–0013 and [0015](../migrations/0015_file_lifecycle.sql), before starting the new API and workers on an existing database. Keep the same database, POSIX repository root and cooperative fencing resource on each process. Use a dedicated test database for integration tests.

### Storage

The default [snapshot service](STORAGE_METERING_SERVICE_EN.md) retains its approximate hourly policy. For time-weighted storage, stop the snapshot schedule, check unresolved OCI uploads and make sure no older writers remain. Preview the integrated policy with the first command. The second command enrolls **all active tenants**, including new tenants discovered in later runs.

```sh
packsphere-storage-metering-worker --integrated --once --dry-run
packsphere-storage-metering-worker --integrated --once
```

Keep `--integrated` on all subsequent runs. Remove `--once` for repeated service. Enrollment is persistent. The snapshot sampler rejects enrolled tenants to prevent overlapping charges. There is no automatic conversion back to snapshots.

- At enrollment the worker reads named artifact sizes and each committed OCI repository blob. Time weighting begins at the next UTC hour. It leaves the partial enrollment hour and all earlier missing hours unfilled.
- A new file, CI artifact or OCI upload records its byte increment in the same transaction as the usage event. A retry of that event adds nothing. Time starts at the database observation of the upload, including a delayed recovery. Filesystem creation and client receipt times are outside this model.
- [Managed file removal and recovery](FILE_LIFECYCLE.md) and OCI garbage collection record signed changes. A tenant retiring with zero active bytes settles through its final hour.
- Settlement uses complete hours only. Adding 3 bytes halfway through an hour containing 12 bytes yields 13 whole byte-hours and carries the remaining half to the next hour. The cursor, carry, consumed changes, usage ledger and outbox commit together per tenant. A pass handles up to 168 outstanding hours per tenant. Repeat if `backlogged` is positive.
- An unexplained difference in total bytes stops integration. Check the mount, pending OCI journal and external writers before retrying. Do not edit the cursor to skip a gap. External deletions, untracked imports, compensating changes with no net size difference and physical backend billing are outside the model.

### Repository publication and transfers

An activated APT/RPM generation counts once. Separate requests that create different generations are distinct jobs. Failed builds, interrupted attempts before activation and rollback commands incur no publication charge. If the accounting commit fails after activation, the API can return `metering_pending: true`. Avoid republishing. Run the worker in the configured mode with `--once --dry-run` to inspect `publish_recovery`, then without `--dry-run` to reconcile. The worker locks existing repositories without modifying files and verifies the active snapshot. A subsequent API publication or rollback also settles the previous intent before replacing `CURRENT`. A conflicting pointer or invalid snapshot requires operator inspection.

Downloads of files, OCI blobs, repository snapshots, mirror files and WebDAV content count only successful ASGI body sends, once per transfer. A failed send excludes that chunk. HEAD, empty responses and rejected ranges produce no usage. This measures the server interface. It cannot prove receipt by a remote client or guarantee accounting if the process or database fails before finalization.

## Italiano

Su un database esistente applicare le migrazioni pertinenti, incluse 0011–0013 e [0015](../migrations/0015_file_lifecycle.sql), prima di avviare API e worker. Tutti i processi devono condividere il database, la radice POSIX e la risorsa di coordinamento per il ripristino. Usare un database dedicato per le prove.

### Spazio occupato

Il [servizio predefinito](STORAGE_METERING_SERVICE_IT.md) conserva le stime orarie. Per misurare lo spazio in funzione del tempo fermare il campionamento precedente, verificare gli upload OCI in sospeso e aggiornare tutti i processi di scrittura. Il primo comando riportato sopra esegue una simulazione. Il secondo attiva il calcolo per **tutti i tenant attivi**, compresi quelli rilevati nelle esecuzioni successive.

Mantenere `--integrated` nelle esecuzioni successive. Togliere `--once` per il servizio continuo. La scelta persiste nel database e blocca il campionamento approssimativo dei tenant già registrati. Il ritorno automatico alle stime non è previsto.

- La misura parte dalla prima ora UTC intera successiva alla registrazione. Il valore iniziale comprende gli artefatti per nome e i blob OCI per repository. Le ore precedenti mancanti e la frazione di ora iniziale restano escluse.
- Ogni nuovo upload file, CI o OCI registra l’incremento di spazio nella stessa transazione dell’evento contabile. I tentativi ripetuti dello stesso evento non aggiungono consumi. Fa fede l’istante di registrazione nel database, anche in caso di recupero tardivo.
- [Cancellazione e ripristino dei file](FILE_LIFECYCLE.md) e raccolta dei blob OCI registrano variazioni con segno. Per un tenant ritirato si calcola anche l’ultima ora di attività.
- Aggiungendo 3 byte a metà di un’ora iniziata con 12 byte si contabilizzano 13 byte-ora e si riporta la metà residua all’ora seguente. Cursore, resto, variazioni elaborate, registro e coda di consegna vengono salvati insieme per tenant. Si recuperano fino a 168 ore complete per tenant a ogni esecuzione. Ripetere finché `backlogged` torna a zero.
- Una differenza inattesa nei byte totali interrompe il calcolo. Controllare mount, registro OCI e scritture esterne. Non alterare il cursore. Restano escluse le cancellazioni esterne, le importazioni non tracciate, le variazioni che si compensano a saldo zero e la tariffazione fisica del backend.

### Pubblicazioni e download

Ogni generazione APT/RPM attivata vale un lavoro. Due richieste che producono generazioni distinte contano separatamente. Una build fallita, un arresto prima dell’attivazione e un rollback non generano addebiti. Se il salvataggio contabile fallisce dopo l’attivazione, l’API può restituire `metering_pending: true`. Evitare di ripubblicare. Eseguire il worker nella modalità configurata con `--once --dry-run`, controllare `publish_recovery` e ripetere senza `--dry-run`. Il worker verifica lo snapshot attivo senza alterare i file. Anche una successiva pubblicazione o un rollback tramite API riconcilia l’operazione precedente prima di sostituire `CURRENT`. Un puntatore incoerente o uno snapshot danneggiato richiedono un controllo.

Per file, blob OCI, repository, mirror e WebDAV si sommano i byte accettati dall’interfaccia ASGI. Un invio fallito esclude il blocco corrispondente. HEAD, risposte vuote e intervalli rifiutati non generano consumi. La misura non garantisce la ricezione dal client né il salvataggio dopo l’arresto del processo o del database prima della registrazione finale.
