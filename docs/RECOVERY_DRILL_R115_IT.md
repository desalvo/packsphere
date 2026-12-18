# Prova di disaster recovery (r115)

Dalla radice del progetto eseguire:

```sh
python -m packsphere.recovery_drill ATTESTAZIONE BUNDLE EXPORT_S3 /percorso/nuova-directory-prova --bucket-configuration CONFIG_BUCKET
```

Omettere `--bucket-configuration` se il recovery set non contiene i metadati
opzionali. Il comando verifica le sorgenti attestate, ripristina il bundle
DB/POSIX **in una directory nuova**, verifica il checkpoint durevole e
l'inventario, poi esegue il controllo di readiness in sola lettura.
Produce un rapporto JSON, preserva lo staging per ispezione e termina con
codice non zero in caso di errore. Non importa database, non scrive su S3,
non attiva Secret o servizi. **Non dimostra la coerenza di un backup online,
la riuscita del failover remoto o il fencing dei writer sullo storage condiviso.**
Mantenere la quarantena finché l'operatore non verifica le dipendenze esterne.
