# Ripristino dei blob tenant S3/Ceph RGW (offline)

Eseguire con **tutti i writer sospesi**. Il comando esporta solo lo spazio oggetti `tenants/<id>/blobs/sha256/` in una nuova directory locale e verifica digest e dimensioni. Database, blob OCI di altri namespace, configurazione e Secret richiedono backup separati.

```sh
packsphere-s3-recovery export MYBUCKET /secure/s3-export --endpoint-url https://rgw.example
packsphere-s3-recovery verify /secure/s3-export
```

Non modifica gli oggetti sorgenti. Il ripristino verso un nuovo bucket è disponibile con `packsphere-s3-recovery restore BUCKET /secure/s3-export --endpoint-url https://rgw-target.example`; rifiuta oggetti già esistenti e verifica ogni upload rileggendolo. Un errore può lasciare un ripristino parziale, da esaminare prima di riprovare. Il recovery completo dell'installazione **non è ancora implementato**. In caso di errore usare una nuova directory. L'elenco S3 non è uno snapshot coerente in presenza di scritture concorrenti.

## Ripresa sicura e verifica della destinazione (r92)

Il ripristino usa PutObject condizionale (`If-None-Match: *`) per impedire sovrascritture concorrenti. Dopo un’interruzione, `restore --resume` verifica byte per byte gli oggetti esistenti e carica solo quelli mancanti. `verify-target` controlla la destinazione senza scrivere. Database e writer devono rimanere sospesi durante il recovery coordinato. Il servizio S3 deve supportare scritture condizionali.

## Controllo preliminare del recupero coordinato (r96)

Dopo aver creato l'attestazione del recovery set offline, prima del ripristino
su un bucket di destinazione eseguire la verifica non distruttiva:

```sh
packsphere-recovery-set preflight recovery-set.json recovery.tar /secure/s3-export \
  bucket-destinazione --endpoint-url https://rgw.example --strict
```

Il comando verifica l'intero bundle DB/POSIX attestato e l'export S3, poi
confronta gli oggetti del bucket di destinazione. Il report indica `restore`
per bucket vuoto, `resume` per recupero parziale e `verify` per recupero
completo. In modalità rigorosa gli oggetti inattesi determinano un errore.
La verifica non scrive nel database o su S3, non sospende i writer e non
costituisce uno snapshot atomico online.
