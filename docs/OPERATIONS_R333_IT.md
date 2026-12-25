# PackSphere 0.1.0 · Build stabile r333

## Scelta della build

Il canale stabile identifica la build in esame. La pubblicazione è un’operazione separata. Prima dell’installazione verificare commit, numero della CI e impronte SHA-256 in qualification.json. Scegliere il pacchetto collaudato sulla distribuzione di destinazione. Conservare il pacchetto precedente e la configurazione insieme a un backup verificato. Arrestare i processi di scrittura prima della copia e provare il ripristino su storage isolato. Il downgrade del pacchetto da solo non annulla le modifiche ai dati.

## Aggiornamento e ritorno alla versione precedente

La CI esegue le prove dalle revisioni r327 fino a r332 su Ubuntu, Debian, Rocky Linux 9 e Rocky Linux 10. Per ogni revisione controllare installazione iniziale, aggiornamento, ritorno alla versione precedente e secondo aggiornamento. Verificare revisione e canale su /api/info. Eseguire packsphere-backup --once e packsphere-audit --once con le impostazioni del sito. Il completamento corretto ora restituisce zero. Verificare la registrazione del backup e il log di audit prima di riattivare la pianificazione.

## Gestione dei mirror

Ogni inventario remoto rifiuta i duplicati e i conflitti tra file e directory in entrambi gli ordini. Caratteri di controllo, nomi FTP irregolari e chiavi S3 esterne al prefisso richiesto interrompono il trasferimento. Controllare l’elenco remoto prima di riprovare. Usare FTPS esplicito per le credenziali. FTP anonimo lascia il traffico in chiaro. Preferire HTTPS con una sorgente attendibile.

## Limiti delle prove

Consultare le due prove indipendenti su macchine virtuali per failover e fencing. Verificare storage e rete del sito prima del deploy. Il servizio parte in modalità gratuita. Le prove Stripe simulano il fornitore. FatturaPA esporta in locale il documento XML verificato. La preparazione della build esclude pagamenti, emissione fiscale e trasmissione.
