# File and tenant lifecycle / Ciclo di vita di file e tenant

## English

Apply [migration 0015](../migrations/0015_file_lifecycle.sql) as part of the ordered database upgrade. Stop older writers before introducing the lifecycle API. Use PostgreSQL for concurrent writers. SQLite supports local installations. Keep the same storage root and recovery fence across all cooperating writers.

Tenant owners and administrators can replace, remove and restore generic files. Operators with the publisher or maintainer role can still upload new names. All paths below are relative to `/api/tenants/{slug}` and require a user bearer token.

| Request | Behavior |
| --- | --- |
| `PUT /artifacts/{name}` | Send a multipart `file` and the current SHA-256 in `If-Match`. Replace the contents, preserve visibility and move the previous version to trash. Identical bytes leave the file unchanged. |
| `DELETE /artifacts/{name}` | Supply the same precondition. Release logical quota immediately and retain the bytes for 30 days. |
| `GET /trash` | Read retained versions, their opaque IDs and the UTC recovery deadlines. |
| `POST /trash/{id}/restore` | Verify content, original uploader and tenant quotas. Restore visibility under the original name if it is free. No new upload charge. |
| `POST /retention` | Preview with `{"older_than_days":90}`. Add `"dry_run":false` to move eligible files to trash. Age is measured from the current file creation or restoration time. |
| `POST /trash/purge` | Preview with `{}`. Apply with `{"dry_run":false}`. Only expired entries qualify. |
| `POST /retire` | Administrator only. Send `{"confirm_slug":"example"}` for the empty tenant named `example`. Retire its namespace permanently and revoke service credentials. |

Obtain `sha256` from `GET /artifacts`. A missing precondition returns 428. A changed digest returns 412. A replacement transfers ownership of the new bytes to the acting user. Restores charge the original uploader when recorded. The reservation, metadata, managed storage delta and transactional audit commit together. Separate immutable APT/RPM generations survive changes to generic files.

Retention and purge process up to 100 entries per call. Set `limit` between 1 and 500 and repeat the applied operation while `truncated` is true. There is no automatic expiration job. New entries can become eligible after a preview. Trash occupies physical storage outside the active quota. Provision capacity accordingly. The [integrated worker](METERING.md) accounts for signed occupancy changes.

On purge the service checks for other references in the same tenant. It retains a shared object while any live file or retained version points to it. A pending publication can block removal. On POSIX it verifies the digest and refuses symlinks. On S3 it issues a delete for the tenant object key. Bucket versioning, storage retention rules and independent backups can keep previous content. After an interruption inspect retained entries and repeat the purge. A completed object deletion may precede the database commit. Recovery is unavailable beyond the 30-day deadline.

Retirement rejects the default tenant, active files, trash, attached mirrors, repositories with data, OCI objects, outstanding reservations and pending publications. Resolve those dependencies first. The tenant row and slug stay reserved for historical references, including audit and usage events. No recursive deletion is performed.

## Italiano

Applicare la [migrazione 0015](../migrations/0015_file_lifecycle.sql) nell’ordine previsto per l’aggiornamento. Fermare i processi di scrittura precedenti. Usare PostgreSQL in presenza di scritture concorrenti e SQLite per l’uso locale. Tutti i processi devono condividere radice dello storage e risorsa di coordinamento per il ripristino.

Le operazioni sui file generici richiedono un proprietario del tenant o un amministratore. I ruoli publisher e maintainer mantengono il permesso di caricare nuovi nomi. I percorsi si riferiscono a `/api/tenants/{slug}` e richiedono un token utente.

| Richiesta | Effetto |
| --- | --- |
| `PUT /artifacts/{name}` | Inviare `file` multipart e lo SHA-256 corrente in `If-Match`. La vecchia versione passa nel cestino, con visibilità invariata. Un contenuto identico non genera un nuovo caricamento. |
| `DELETE /artifacts/{name}` | Stesso controllo sullo SHA-256. La quota logica si libera subito e il ripristino rimane disponibile per 30 giorni. |
| `GET /trash` | Elenca le versioni nel cestino, gli identificatori e le scadenze UTC. |
| `POST /trash/{id}/restore` | Controlla contenuto e quote. Ripristina nome e visibilità originali se il nome è libero. Nessun nuovo addebito per il trasferimento. |
| `POST /retention` | Simulare con `{"older_than_days":90}`. Aggiungere `"dry_run":false` per spostare nel cestino i file idonei. L’età decorre dalla creazione o dal ripristino della versione corrente. |
| `POST /trash/purge` | Simulare con `{}`. Eseguire con `{"dry_run":false}`. Sono ammesse solo le voci scadute. |
| `POST /retire` | Solo amministratori. Inviare `{"confirm_slug":"example"}` per ritirare definitivamente il tenant vuoto `example` e revocare le credenziali di servizio. |

Il valore `sha256` proviene da `GET /artifacts`. L’assenza di `If-Match` restituisce 428. Una versione cambiata restituisce 412. I nuovi byte dopo una sostituzione ricadono sulla quota di chi esegue l’operazione. Al ripristino si riapplica la quota dell’autore originale, se noto. Prenotazione, metadati, variazione dello spazio e audit vengono salvati nella stessa transazione. Le generazioni APT/RPM pubblicate restano indipendenti.

Conservazione e svuotamento elaborano fino a 100 voci per chiamata. Si può scegliere un `limit` tra 1 e 500. Ripetere l’operazione effettiva finché `truncated` torna falso. L’eliminazione fisica richiede un’esecuzione esplicita. Altri file possono maturare i requisiti dopo la simulazione. Dimensionare lo spazio fisico tenendo conto anche del cestino, escluso dalle quote attive. Il [worker integrato](METERING.md) considera sia gli incrementi sia le diminuzioni.

Lo svuotamento conserva ogni oggetto ancora referenziato da un file attivo o da un’altra versione nel cestino dello stesso tenant. Una pubblicazione pendente può bloccare la rimozione. Su POSIX il servizio verifica l’impronta e rifiuta i collegamenti simbolici. Su S3 richiede la cancellazione della chiave. Il versionamento del bucket, le regole del backend e i backup indipendenti possono conservare copie. Dopo un’interruzione controllare il cestino e ripetere lo svuotamento. Una cancellazione fisica può precedere la conferma nel database. Dopo i 30 giorni il ripristino non è disponibile.

Il tenant predefinito è protetto. Prima del ritiro risolvere i riferimenti a file attivi, cestino, mirror, repository con dati, oggetti OCI, prenotazioni e pubblicazioni pendenti. Il record e il nome del tenant restano riservati per la cronologia, inclusi audit e consumi. Nessuna eliminazione ricorsiva.
