# Ripristino PostgreSQL offline (r64)

Per il ripristino e necessario `pg_restore` e un database PostgreSQL di destinazione gia creato e **vuoto**, diverso da quello sorgente. Il comando verifica il catalogo del backup, la dimensione, l’impronta SHA-256 e l’indice TOC dell’archivio PostgreSQL. Rifiuta i database non vuoti ed esegue `pg_restore` con `--single-transaction`, `--exit-on-error`, `--no-owner` e `--no-privileges`. Non crea database, non elimina tabelle, non sovrascrive oggetti preesistenti.

```bash
packsphere-backup-restore 12 --postgres-target-url 'postgresql://restore_user@db-host/recovery_database'
```

Questa procedura ripristina **solo il database**: artefatti generici, blob OCI, secret, PVC e volumi devono essere recuperati con una procedura separata. Fermare tutti i writer durante il ripristino, testare su una destinazione non produttiva e verificare la coerenza con lo storage prima di usare il database. Non inserire password nella cronologia shell.
