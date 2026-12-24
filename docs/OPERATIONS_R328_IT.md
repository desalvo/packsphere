# PackSphere 0.1.0 r328

## Aggiornamento

Per passare dalla r327 arrestare tutti i processi di scrittura ed effettuare un backup verificato del database, della directory dati e dello storage a oggetti. Verificare che PACKSPHERE_DATABASE_URL identifichi il database desiderato. Il comando python scripts/migrate_postgres.py elenca le migrazioni da applicare. Dopo il controllo aggiungere --apply. La 0014 registra lo stato degli account, la 0015 conserva gli elementi nel cestino e i tenant ritirati. Tenere server e worker alla stessa revisione. SQLite è destinato alla modalità autonoma. Conservare il database di origine per il ripristino.

## Account, ruoli e quote

La schermata amministrativa consente di disabilitare, riattivare e rimuovere un utente. Prima di disabilitare un proprietario assegnare la proprietà a un altro utente attivo. Il passaggio avviene nella stessa transazione. La rimozione è definitiva, sostituisce il nome con un identificativo casuale e mantiene i riferimenti per la contabilità e lo storico. Le sessioni utente e OCI sono revocate tramite una generazione persistente. La disconnessione invalida tutte le sessioni personali. Modificare la password o disabilitare l'utente revoca anche le chiavi di servizio e di mount. Quando cambia un ruolo il sistema revoca le chiavi del tenant coinvolto e i token di mount che lo includono. Per una quota illimitata impostare null. Zero impedisce nuovo consumo.

## File e registri

Prima di sostituire o eliminare un file leggere il suo SHA-256 e usarlo come If-Match. Se il valore è cambiato, ricaricare il file prima di decidere. Il cestino trattiene il contenuto per 30 giorni. Provare retention e pulizia con dry_run prima dell'applicazione. Il ritiro di un tenant richiede conferma del nome e assenza di contenuti incompatibili. Nel registro OCI la rimozione del tag lascia il manifest immutabile. Per recuperare spazio controllare le dipendenze, eliminare esplicitamente il manifest per digest e simulare la raccolta dei blob orfani dopo il periodo di grazia. I file possono risiedere su S3. Registri OCI e repository usano un filesystem POSIX condiviso.

## Accesso in sola lettura

Creare una credenziale personale limitata ai tenant e ai progetti necessari. Il percorso WebDAV /dav/tenant/oci/progetto espone tags, manifests e blobs. Per SFTP scegliere protocol=sftp. Il nome utente è quello dell'account e la password è il token pssftp_ mostrato una sola volta. Le credenziali DAV e SFTP sono distinte. I filtri di progetto si applicano ai repository e a OCI. I file generici condividono l'ambito del tenant.

Per il gateway installare l'extra sftp e predisporre una chiave host SSH privata permanente con permessi 0600. Eseguire packsphere-sftp --host-key /percorso/host_ed25519 su un account di servizio con la stessa configurazione del server. Per impostazione iniziale ascolta su 127.0.0.1, porta 2222. Verificare l'impronta della chiave con un canale indipendente. Non sono disponibili shell, inoltro porte o operazioni di scrittura.

## Operazioni e ripristino

GET /api/admin/metrics restituisce stato della coda, messaggi non consegnati, spazio, backup e intenti di audit rimasti senza esito. GET /metrics offre i contatori al monitoraggio autenticato. Controllare le evidenze prima di registrare una decisione su un intento. Il controllo di integrità di un backup confronta dimensione e digest. Ripetere anche il ripristino su una destinazione isolata.

I backup e le pubblicazioni immediate, i rollback e le verifiche di backup condividono il limite della coda globale. Alla saturazione l'API risponde 429. Si possono annullare solo lavori ancora in attesa. Le operazioni dirette in corso rinnovano la concessione ogni 15 minuti e vanno verificate manualmente se scade dopo un'ora. Prima della cattura coordinata configurare la stessa risorsa PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE su tutti i writer PostgreSQL e sul processo di cattura. Servono controlli esterni per bloccare i client che scrivono direttamente nello storage.

## Sandbox commerciale

La migrazione 0016 separa gli eventi simulati dai consumi dei clienti e dalla contabilità amministrativa. Come amministratore aprire la contabilità, selezionare un tenant di prova e avviare un abbonamento Starter o Team. Provare rinnovo fallito e successivo recupero, rifiuto e accettazione della fattura, annullamento e rimborso dell'ultimo periodo pagato. Controllare ordine degli eventi e riconciliazione. Riutilizzando lo stesso identificativo per una richiesta identica si evitano duplicati. Un riutilizzo incoerente o un evento fuori sequenza restituisce HTTP 409.

Il simulatore locale usa importi fissi in euro e non accetta dati di pagamento. Le notifiche esterne sono disattivate per impostazione iniziale. Per una prova isolata creare una chiave casuale dedicata PACKSPHERE_SANDBOX_WEBHOOK_SECRET di almeno 32 byte. Non usare chiavi di produzione. Il contratto degli eventi firmati è in docs/COMMERCIAL_SANDBOX.md. La sandbox non effettua incassi né invii fiscali e non modifica i permessi dei tenant. Ogni documento riporta NON_FISCAL.
