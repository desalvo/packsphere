# Verifica S3 finale del recovery — r117

Il recovery coordinato ora **blocca la procedura in caso di incertezza** dopo il caricamento degli oggetti S3. Richiede un confronto remoto rigoroso in sola lettura con l'export attestato e rifiuta esplicitamente report privi di `complete: true`, con oggetti mancanti o inattesi, oppure con un numero di oggetti verificati inferiore all'attestazione. Lo staging locale viene conservato per la diagnosi e un successivo resume esplicito. Il solo conteggio degli upload riusciti non costituisce prova di integrità.

Anche il controllo di readiness richiede un report completo per la verifica indipendente. Una dichiarazione dell'operatore non prevale su un mismatch remoto. Queste modifiche non realizzano il backup online coerente PostgreSQL/storage, il fencing fisico dei writer isolati o l'attivazione automatica. Fermare i writer e verificare separatamente PostgreSQL e Secret prima di un uso in produzione.
