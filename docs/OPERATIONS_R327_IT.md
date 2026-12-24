# Aggiornamento e disponibilità

Per aggiornare PostgreSQL dalla r326, fermare i processi di scrittura, verificare una copia di sicurezza e applicare le migrazioni da 0011 a 0013 in ordine. Controllare il piano con python scripts/migrate_postgres.py e usare --apply soltanto sul database previsto con il backup disponibile. Mantenere applicazione e worker alla stessa revisione. Per gli upload OCI storici privi di evidenze non è possibile attribuire con certezza il consumo a un singolo utente.

Usare GET /healthz per la vitalità del processo e GET /readyz per accettare traffico. La seconda verifica controlla il database, la directory dati, lo spazio libero e, se configurato, il bucket S3. Autorizzare HeadBucket sul bucket. In caso di errore o ritardo viene restituito 503. Verificare database, mount e bucket prima di riavviare i worker. Questa verifica da sola non certifica il failover.

# Contabilizzazione e ripristino

I download sono contabilizzati in base ai byte accettati dal server ASGI. Un problema di rete o del proxy può ancora impedire la consegna al client. Ogni pubblicazione completata corrisponde a una generazione. Controllare le pubblicazioni pendenti confrontandole con la generazione attiva prima di riprovare. Distinguere lo spazio fisico dalle quantità logiche addebitabili quando si verifica la deduplicazione.

Prima di attivare il servizio ripetere la prova di ripristino con database e bucket isolati per origine e destinazione. Verificare i download di file e blob OCI dopo il ripristino. Una prova su una sola macchina lascia da verificare il blocco fisico delle scritture, il guasto di host indipendenti e il recupero del sito.

## Verifica dei pacchetti

I pacchetti prelevati da GitHub Actions sono build di prova. Per il controllo degli indici la CI genera una chiave temporanea. APT verifica l'indice e confronta il DEB scaricato con quello appena prodotto. Il test RPM firma una copia privata e avvia DNF su Rocky Linux 10.2 in un contenitore senza rete. DNF verifica sia i metadati sia la firma del pacchetto e risolve le dipendenze nell'immagine. La chiave viene eliminata e la copia firmata rimane esclusa dagli artefatti. Prima della distribuzione servono le chiavi del gestore, un host di destinazione e la verifica dei servizi e delle regole SELinux.
