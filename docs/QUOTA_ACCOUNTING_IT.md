# Quote e contabilizzazione degli upload

Seguire le [istruzioni di aggiornamento](OPERATIONS_R327_IT.md) prima di avviare i processi di scrittura. Tutte le istanze API devono condividere PostgreSQL e il filesystem OCI, anche quando i file generici risiedono su S3.

## Criteri di conteggio

| Upload | Utente a cui è attribuito | Spazio del tenant |
| --- | --- | --- |
| File con nome | Utente autenticato | Dimensione logica per nome, anche se il contenuto è identico |
| CI | Creatore della credenziale, oppure proprietario del tenant per GitHub OIDC | Come per i file con nome |
| OCI monolitico o ripreso | Primo autore della pubblicazione riuscita per blob e repository, identificato dal soggetto del token OCI o dal creatore della credenziale | Una copia per repository e digest SHA-256 |

La quota personale include tutti i tenant e le prenotazioni attive. La quota del tenant include file, blob OCI pubblicati e prenotazioni attive. Ripubblicare lo stesso blob nello stesso repository conserva il proprietario. Gli upload storici senza autore verificabile restano a carico del solo tenant. La metrica esclude staging, manifest, mirror e indici generati. I blob OCI replicati o copiati a mano concorrono all'inventario del tenant senza attribuzione automatica a persone o eventi di upload.

L'API di utilizzo espone `storage_breakdown`, spazio totale `storage_bytes`, upload automatici cumulati `upload_bytes` e totali del registro `ledger_totals` comprensivi degli eventuali aggiustamenti manuali. Gli eventi conservano gli identificativi positivi dei file e usano quelli negativi del registro per OCI. Le chiavi automatiche degli upload sono riservate al server.

## Recupero

PostgreSQL acquisisce prima il lock globale dell'utente, poi quello del tenant. Ricalcola i consumi dopo la preparazione del journal e mantiene i lock fino al commit dei metadati. SQLite è destinato alle installazioni autonome.

Prima della rinomina il server registra l'intenzione di pubblicazione e il potenziale proprietario. Un arresto dopo la rinomina può lasciare un record in stato `prepared`. Il file presente occupa comunque quota. La conferma ordinaria registra nella stessa transazione journal, consumi, outbox e audit dell'upload. Il recupero verifica percorso, lunghezza e SHA-256 e registra journal e consumi mancanti senza simulare una risposta HTTP riuscita.

1. Esaminare le operazioni pendenti con `packsphere-publication-scheduler --once --oci-only --dry-run`.
2. Dopo la verifica applicare le operazioni confermate con `packsphere-publication-scheduler --once --oci-only --apply-verified`.
3. Controllare le voci storiche con `packsphere-oci-metering-reconcile --tenant-id 1`, sostituendo l'ID del tenant. Aggiungere `--apply` solo dopo il controllo. Il limite `--limit` arriva a 10.000 righe. Un risultato troncato lascia voci storiche da controllare.
4. Verificare le coppie registro/outbox con `packsphere-usage-reconcile --tenant-id 1`. Analizzare separatamente file assenti o checksum discordanti. I comandi non ricreano i dati mancanti.

Per i test impostare `PACKSPHERE_TEST_POSTGRES_URL` su un database PostgreSQL di laboratorio con permesso di creare schemi. Eseguire `python -m pytest -q tests/test_quota_postgres.py tests/test_quota_ownership.py`. Ogni test PostgreSQL crea e rimuove un proprio schema con nome casuale.
