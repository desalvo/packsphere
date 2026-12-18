# Backup e ripristino offline degli artefatti POSIX

Questa procedura genera uno snapshot verificabile degli artefatti, NON un backup transazionalmente coordinato con il database. Fermare le scritture durante l'acquisizione; eseguire separatamente il backup PostgreSQL/SQLite, registrando il medesimo punto di ripristino. Non supporta S3. Symlink e hard link sono rifiutati.

```bash
packsphere-artifact-snapshot create /srv/packsphere/storage /secure/backups/artifacts.tar
packsphere-artifact-snapshot verify /secure/backups/artifacts.tar
packsphere-artifact-snapshot restore /secure/backups/artifacts.tar /srv/packsphere/restore-new
```

Il manifest contiene SHA-256 per ogni file; il restore verifica tutti i contenuti e usa una directory di destinazione nuova. Conservare gli archivi fuori sede con permessi stretti. Non equivale a un ripristino PostgreSQL o S3.
