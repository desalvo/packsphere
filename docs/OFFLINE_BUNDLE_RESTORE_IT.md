# Ripristino offline PostgreSQL e POSIX

Sospendere tutte le scritture di PackSphere prima di creare il bundle. Verificare l’archivio prima del ripristino. Predisporre sul sistema di destinazione un database PostgreSQL **separato e vuoto** con credenziali e permessi adeguati.

```bash
packsphere-offline-bundle verify /secure/backups/recovery.tar
packsphere-offline-bundle restore /secure/backups/recovery.tar /srv/packsphere/restore-new \
  --postgres-source-url 'postgresql://source_user@source-host/packsphere' \
  --postgres-target-url 'postgresql://restore_user@restore-host/packsphere_recovery'
```

Il comando verifica database e artefatti, ripristina i file in una nuova directory, controlla che il database sia vuoto, valida il dump con `pg_restore --list`, ricontrolla la destinazione e importa con `--single-transaction --exit-on-error`. Non sovrascrive intenzionalmente database o directory esistenti. In caso di errore di importazione, i file preparati rimangono disponibili per diagnosi. Secret, configurazioni esterne e oggetti S3 non sono inclusi; il passaggio in produzione richiede validazione e attivazione manuale. Prima dell’uso produttivo collaudare PostgreSQL reale.
