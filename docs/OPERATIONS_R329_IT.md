# PackSphere 0.1.0 r329 · Canale RC

## Prima dell’installazione

Verificare il commit su GitHub e il risultato del job di qualificazione RC sullo stesso commit. Conservare il rapporto con i file di installazione e confrontarne i digest SHA-256 prima dell’uso. Il canale rc identifica una candidata in valutazione. Non attiva la pubblicazione né autorizza il passaggio in produzione.

## Aggiornamento e ritorno alla revisione precedente

La r329 mantiene lo schema della r328. Sospendere le scritture, salvare database, segreti e dati, verificare il ripristino su una destinazione isolata e controllare il piano delle migrazioni. Per r327 seguire anche le istruzioni r328. Aggiornare API e worker insieme. Confrontare versione, revisione e canale in /api/info e controllare /readyz. Verificare un caricamento privato e una lettura parziale dopo il riavvio. Se il controllo fallisce, mantenere il blocco e ripristinare software e dati coerenti prima di riaprire le scritture.

## Limiti delle prove

La CI usa due VM per scenario HA, un ambiente isolato per il ripristino e un cluster Kubernetes temporaneo per il riavvio. Verificare sul sito TLS, storage e instradamento. S3 conserva file generici e backup. OCI e repository usano storage POSIX. I download sono misurati sui byte inviati dall’applicazione. Le integrazioni commerciali restano simulate e i documenti non hanno valore fiscale.
