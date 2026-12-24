# Worker coordination during recovery capture / Coordinamento dei processi durante la cattura

## English

Set `PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE` to the same nonempty string (up to 200 characters) on every writer, including scheduled jobs and manual maintenance shells. Point `PACKSPHERE_DATABASE_URL` at the same PostgreSQL database. Pass that exact string as `distributed_lock_resource` and an engine for that database as `distributed_lock_engine` to `coordinated_capture.capture`. Restart existing processes before relying on the barrier. Leaving the variable unset disables this protection.

* Outbox delivery, retries and manual replay, reservation expiry, publication recovery, storage metering and manual audit pruning hold a shared advisory lock through the database commit or rollback. The next event or tenant can be deferred independently. Completed transactions remain committed.
* OCI cleanup holds a verified session lock while it removes expired uploads and syncs their parent directories. The optional staging pass acquires its own lock. Mirror state repair also takes the barrier and still requires all mirror writers to stop.
* A conflicting capture stops a one-shot write with a nonzero exit status. Periodic outbox, reservation, publication recovery and OCI cleanup workers defer and retry. They release locks before waiting. Read-only previews can still run. Rerun a deferred one-shot operation after capture.

Use transactional PostgreSQL connections and session affinity for filesystem operations. A lost session cannot undo a completed unlink. Check the affected storage and rerun the preview if the connection fails. The barrier cannot stop clients that bypass PackSphere or use another resource. Isolate direct storage and database access separately. Keep offline restore targets and exported evidence outside live storage.

## Italiano

Impostare `PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE` con lo stesso valore non vuoto (massimo 200 caratteri) su tutti i processi che scrivono, incluse le attività pianificate e le sessioni di manutenzione manuale. Usare lo stesso database PostgreSQL in `PACKSPHERE_DATABASE_URL`. In `coordinated_capture.capture` fornire il medesimo valore come `distributed_lock_resource` e un motore per lo stesso database come `distributed_lock_engine`. Riavviare i processi esistenti prima della cattura. Senza la variabile la protezione è disattivata.

* L’invio e il recupero degli eventi dell’outbox, la scadenza delle prenotazioni, il recupero delle pubblicazioni, la misurazione dello spazio e la pulizia manuale dell’audit mantengono un blocco condiviso fino al commit o al rollback. Il processo può rinviare l’evento o il tenant successivo. Le transazioni completate restano valide.
* La pulizia OCI verifica il blocco di sessione durante la rimozione dei caricamenti scaduti e la sincronizzazione delle directory. I file temporanei hanno un passaggio indipendente. Anche la riparazione dello stato dei mirror acquisisce il blocco e continua a richiedere l’arresto di chi scrive sui mirror.
* Durante una cattura le scritture eseguite una sola volta terminano con codice diverso da zero. I processi periodici per outbox, prenotazioni, recupero pubblicazioni e pulizia OCI riprovano dopo un’attesa senza blocchi. Le anteprime in sola lettura restano disponibili. Ripetere i comandi rinviati al termine della cattura.

Usare transazioni PostgreSQL e una connessione stabile allo stesso backend per le operazioni sul filesystem. Se la connessione cade dopo una cancellazione, controllare lo storage e ripetere l’anteprima. Limitare separatamente gli accessi diretti al database e allo storage. Un client esterno o configurato con una risorsa diversa può ignorare il blocco. Tenere destinazioni di ripristino ed esportazioni fuori dallo storage attivo.
