# Ripristino verificato SQLite offline (0.1.0-r63)

PackSphere può verificare un backup SQLite presente nel catalogo e ripristinarlo **esclusivamente in un nuovo file locale**. Questa funzione non ripristina artefatti, blob OCI, PostgreSQL, chiavi, volumi, oggetti remoti o risorse Kubernetes e non sostituisce un piano di disaster recovery completo.

## Procedura

1. Fermare applicazione e servizi di manutenzione prima di valutare il passaggio al database ripristinato. Conservare intatti origine e backup.
2. Individuare l'ID del backup nel catalogo amministrativo.
3. Utilizzare le stesse configurazioni `PACKSPHERE_DATABASE_URL`, `PACKSPHERE_STORAGE_ROOT` e del backup dell'installazione originale.
4. Verificare il backup: `packsphere-backup-restore 12`. Sono controllati metadati, dimensione, SHA-256 e SQLite `PRAGMA integrity_check`.
5. Ripristinare in un percorso **non esistente** dentro una directory già presente: `packsphere-backup-restore 12 --restore-to /srv/packsphere/restore/new-database.sqlite3`.
6. Verificare il file prodotto, con permessi 0600. Solo dopo una decisione amministrativa e a PackSphere fermo, configurare il nuovo database; non sovrascrivere il database originale.

Il comando rifiuta destinazioni esistenti e dump PostgreSQL. Installa atomicamente il file verificato mediante hard link da file temporaneo e sincronizza la directory. Non elimina il database originale.

Il recupero PostgreSQL richiede una procedura distinta con `pg_restore` su un nuovo database, verifica compatibilità migrazioni e ripristino indipendente degli artefatti. Il backup corrente contiene soltanto il database.
