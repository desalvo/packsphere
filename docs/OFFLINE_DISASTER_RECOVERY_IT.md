# Bundle offline di recupero database e artefatti

Arrestare tutte le scritture di API e worker prima dell'acquisizione. Esportare il database con backup SQLite coerente oppure `pg_dump -Fc`, poi creare un archivio unico con dump e artefatti POSIX. L'opzione `--quiesced` è una dichiarazione dell'operatore, non un blocco tecnico delle scritture. Non eseguire online senza finestra di manutenzione.

```bash
packsphere-offline-bundle create /secure/backups/db.dump /srv/packsphere/storage /secure/backups/recovery.tar --quiesced
packsphere-offline-bundle verify /secure/backups/recovery.tar
packsphere-offline-bundle restore /secure/backups/recovery.tar /srv/packsphere/recovery-new
```

Sono verificati hash del database, archivio artefatti e singoli file. Il restore prepara una nuova directory; NON importa automaticamente il dump PostgreSQL. Ripristinare il dump in un database vuoto e separato, configurare Secret e deployment a parte. S3 non è compreso. Non sovrascrivere l'installazione attiva.
