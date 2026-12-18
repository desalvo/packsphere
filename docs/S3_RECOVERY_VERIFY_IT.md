# Verifica sorgente per disaster recovery S3

Con tutte le scritture sospese, esportare i blob tenant ed eseguire `packsphere-s3-recovery verify-source BUCKET_SORGENTE DIRECTORY_EXPORT --endpoint-url URL`. Il comando rilegge i contenuti e confronta esattamente chiavi, dimensioni e SHA-256. Mantenere i writer fermi durante la verifica. Non sostituisce uno snapshot atomico né un backup coordinato del database.
