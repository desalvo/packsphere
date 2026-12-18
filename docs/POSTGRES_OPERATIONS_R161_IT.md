# Recupero autonomo database PostgreSQL (r161)

Usare `python -m packsphere.postgres_online_backup backup FILE` per il dump MVCC online del solo database, `inspect FILE` per verificare l’indice effettivo dell’archivio e `restore FILE --target-database-url postgresql://server/isolated` per il ripristino in database vuoto isolato predisposto dal DBA. Nessuna coerenza atomica con S3/POSIX, nessuna riattivazione automatica o cancellazione dei dati esistenti. È necessario un collaudo reale PostgreSQL per la certificazione.
