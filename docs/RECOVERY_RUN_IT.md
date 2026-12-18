# Preparazione guidata del ripristino offline (r97)

`packsphere-recovery-run` verifica l'attestazione del recovery set (DB/POSIX ed export S3) **prima** di modificare le destinazioni. Se configurata, verifica preliminarmente la destinazione S3; può riempire un bucket vuoto, mentre per riprendere un restore parziale è necessario `--resume`. Gli oggetti sono creati condizionalmente e verificati mediante rilettura. La destinazione locale deve **non esistere**. Se il restore remoto fallisce, i dati locali preparati sono conservati per ispezione.

```
packsphere-recovery-run recovery-set.json recovery.tar /secure/s3-export /new/local/restore --bucket new-recovery-bucket --endpoint-url https://rgw.example
```

Questo comando **non** realizza un restore transazionale di tutti i componenti: importazione PostgreSQL, attivazione dei Secret, applicazione della configurazione e switch dell'istanza rimangono manuali. Un errore S3 può lasciare un restore parziale: verificarlo e ripetere con una nuova directory locale e `--resume`. Tutti i writer devono rimanere sospesi. Non è un fencing fisico, uno snapshot online o un failover senza interruzioni.
