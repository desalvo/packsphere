# Controllo di readiness del ripristino — r114

Il controllo di readiness, in sola lettura, verifica gli input attestati e il checkpoint dello staging locale, quindi richiede evidenze dichiarate esplicitamente dall'operatore. **Non avvia servizi e non attiva nulla**.

Eseguire `python -m packsphere.recovery_readiness ATTESTAZIONE BUNDLE EXPORT_S3 DIRECTORY_STAGING`. Risultato JSON e codice 3 (non pronto), 2 (input non valido), 0 (pronto per una **attivazione manuale**). Indicare `--postgres-verified --s3-verified --secrets-verified --writers-stopped --operator-approved` soltanto dopo avere verificato separatamente ciascuna condizione. Se nel recovery set è attestata la configurazione del bucket, aggiungere `--bucket-configuration FILE --bucket-configuration-verified` dopo averne verificato l'effettiva applicazione.

Le opzioni rappresentano dichiarazioni dell'operatore, **non prove remote raccolte automaticamente**. L'esito 0 non certifica la sicurezza del riavvio: attesta solo la congruenza tra checkpoint locale e controlli dichiarati. Mantenere i writer arrestati e completare la revisione operativa prima della riattivazione. Lo stato remoto PostgreSQL, il bucket S3 e le credenziali non vengono ricontrollati da questo programma.
